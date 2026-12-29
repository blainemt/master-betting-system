# CLA-270 — Implementation Prototype: "5. Status at 5:23 PM PT"

Claude Architect, Worker 6. Written 2026-12-27, 08:59–09:32 AM PT.
Source section: `research/discovery/all_sport_booster_universe.md` (GB-145), section 5.
Prototype, fixtures and outputs: `research/claude_architect/reports/CLA-270_scripts/`.

## 0. Summary

Section 5 of the GB-145 booster write-up is two lines of queue status: at 5:23 PM PT on Dec 26, seven Claude briefs had just been picked up and one Freebuff job was still waiting. It makes no betting claim, so there is nothing in it to backtest directly. What it does record is that **every rule in sections 1–4 was an untested hypothesis at that moment**. The prototype turns that into something the builders can read: for any timestamp, which GB-145 rules had been tested on data they were not drawn from, what the verdict was, and what a builder may therefore do with a leg that depends on the rule.

What was built and run (all in `jq`; Python is refused in this runner, so the Python port and its unit tests are written but were never executed):

1. **Job timeline.** 917 start and end events from the append-only worker and run logs, joined to the 290 queue items plus the Freebuff job. For any time T each job is `not_queued`, `queued`, `running`, `reported` or `requeued`.
2. **Rule status.** A registry of 16 GB-145 rules (12 that need evidence, 4 standing owner rules) linked to 24 research jobs and 37 verdicts. For any T each rule gets an evidence status and a builder action.
3. **Leg status feed.** Each candidate leg gets the rules it depends on, their actions, a gate (`allow`, `shadow`, `block`) and a price-anchored probability. Written for the Dec 27 slate: 1,295 rows.

Main results:

- **Section 5 reproduces exactly from the logs.** At 5:23:30 PM PT the resolver returns CLA-072 running on the serial runner (since 5:22:47), CLA-073 to CLA-078 running on workers 5, 2, 3, 4, 7 and 8 (since 5:23:06), and FBQ-821 queued. FBQ-821 waited 33 minutes for a slot and finished at 6:13:58 PM.
- **Four of the twelve evidence-gated rules were settled within half an hour; six waited about eight hours.** CLA-072's table of 232 real fills qualified three pricing rules 19 minutes after the write-up, and CLA-073's backtest qualified the tail-total rule at 26 minutes. Six more got their first out-of-sample verdict 473 to 493 minutes later, in the overnight validation wave. Two still have none (live cushion scanner, RFQ haircut map).
- **As of now:** 2 rules are rejected (same-game haircut as a pricing rule; role-locked NO ceilings as a selection signal), 5 hold only under a stated condition, 2 are supported outright, 1 is null, 2 are design-only, and the 4 standing rules are enforced regardless.
- **A class's track record is not a usable "status".** I labelled every sport × class × price-band cell from earlier slates only and scored the next slate, on 16,267 graded candidate legs over 22 slates. Legs in cells flagged as under-delivering then hit 0.7 points *above* their mid (SE 0.7); at asks of 90–98c they hit 1.9 points above (SE 0.8). No cell ever reached the failing threshold. Shifting the probability by the class's earlier gap made Brier worse by 0.00006 (SE 0.00008). This agrees with three earlier nulls (CLA-173, CLA-210, CLA-262). The feed therefore carries the class label for information only and never moves a probability with it.
- **The queue file is not a reliable record of what evidence exists.** Two finished reports sit behind a `failed` or re-queued status (CLA-213, CLA-263), and three jobs are marked completed where the log's outcome is a timeout or a failure. The resolver uses the logs and the report file, not the queue status.
- **Tickets were placed while the rules that bear on them were still unvalidated.** Seven ledger rows are time-stamped 6:36–9:09 PM on Dec 26, $34.94 of stake in total. Five of them carry a logged pre-bet audit verdict of `BLOCK`. All six that have been graded lost, with 3 to 10 missed legs each against the one miss Protected Picks allows. This is ledger evidence only and was not checked against the exchange.

Recommendation: run the feed in shadow from today, keep the probability anchored on the mid, and make `block` binding in the placer path before anything else. The decision that needs the owner is the last one, since it changes placement behaviour.

## 1. What section 5 says, and what the prototype computes

The section reads, in full:

> - CLA-072 (priority 0) was picked up by the Claude drain loop at 5:22 PM PT. CLA-073 through CLA-078 were picked up by parallel workers 5, 2, 3, 4, 7 and 8 at 5:23 PM PT.
> - Freebuff job `queue/00_FBQ-821_kalshi_combo_multiplier_near_guaranteed_legs.txt` was dropped with the `00_` priority prefix. It was still waiting for a free Freebuff slot at 5:23 PM PT.

An earlier brief on this document noted that this heading "carries nothing testable" (CLA-177 notes). That is right for hit rates. The implementable content is the status itself:

- **Evidence status** is my term for where a rule stands at a given time: no study started, study running, design report only, or a verdict from a test on data the rule was not drawn from.
- **Status gate** is the decision a builder takes from it for one leg: use it, carry it in shadow, or refuse it.

The feed answers three questions that the pre-bet audit currently cannot:

1. Which rule is this leg relying on?
2. Had that rule been tested when the ticket was built, and what did the test say?
3. Is the builder citing a rule that was rejected?

Scope is the six core sports. GB-145 also covers soccer, darts, cricket, tennis and international basketball; none of that is carried into the registry or the leg feed.

## 2. Data on disk

| Input | Used for | Rows |
|---|---|---|
| `research/claude_architect/worker2.log` … `worker8.log` | Parallel-runner `START`, `DONE`, `FAIL` and lockout lines | 823 events |
| `research/claude_architect/runs.jsonl` | Serial-runner start and end events | 94 events |
| `research/claude_architect/queue.json` | Titles, queue entry time, report path, queue status (used for parity only) | 290 items |
| `research/freebuff_runs/logs/nonstop_daemon.log`, the job's `.status.json`, the queue file's modification time | FBQ-821 entry, launch and finish | 3 events |
| `ls -l` of `research/claude_architect/reports/` | Report file size and last-write time | 267 files |
| `CLA-262_scripts/legs_panel.jsonl` | Graded candidate legs, Dec 3–26 (tracker quotes before tip, plus the Dec 26 graded universe) | 34,514 rows, 16,267 eligible and graded |
| `CLA-262_scripts/legs_d27.jsonl` | Dec 27 candidate legs, quotes 06:08–08:13 PT | 1,295 rows |
| `data/real_kalshi_combos.jsonl` | Seven tickets time-stamped after the write-up on Dec 26 | 7 rows, 6 graded |
| Research notes and closing summaries for CLA-072, 073, 076, 171–179, 205–216, 261, 262 | Verdicts in the rule registry | 37 verdict entries |

All timestamps in these logs carry a fixed −08:00 offset. The parser assumes it and would need a change for any log written under daylight time.

## 3. Stage A and B: job timeline and status at time T

### 3.1 Definitions

An **attempt** is one start event paired with the next end event from the same runner and worker. A job's status at time T is:

```
status_asof(job, T):
    if job.added_t > T:                       -> not_queued
    started  = attempts with start <= T
    report_t = latest end <= T among attempts that ended "completed" or "error_with_report"
               else queue-file finish time if the job has no logged attempts (jobs older than the logs)
               else report-file write time if <= T
    if no started attempt:                    -> reported if report_t else queued
    last = most recent started attempt
    if last.end is null or last.end > T:      -> running
    if last ended completed / error_with_report, or report_t exists: -> reported
    otherwise                                 -> requeued   (lockout, failure or timeout, no report)
    also return has_report = (report_t exists), report_t
```

`has_report` is kept apart from the status so that a re-run in progress does not hide a report that already exists.

### 3.2 Reproduction of section 5

Status at 2026-12-26 17:23:30 PT, computed from the logs:

| Job | Status | Runner | Since | Report landed |
|---|---|---|---|---|
| CLA-072 | running | serial drain loop | 17:22:47 | 17:42:56 |
| CLA-073 | running | parallel, worker 5 | 17:23:06 | 17:49:40 |
| CLA-074 | running | parallel, worker 2 | 17:23:06 | 17:58:06 |
| CLA-075 | running | parallel, worker 3 | 17:23:06 | 17:44:21 |
| CLA-076 | running | parallel, worker 4 | 17:23:06 | 17:49:50 |
| CLA-077 | running | parallel, worker 7 | 17:23:06 | 17:44:59 |
| CLA-078 | running | parallel, worker 8 | 17:23:06 | 17:43:36 |
| FBQ-821 | queued | Freebuff | queue file written 17:22:51; launched 17:55:40 | 18:13:58 |

This matches the section line for line, including the worker order. The Freebuff job waited 32 minutes 49 seconds and ran 18 minutes 18 seconds.

### 3.3 The four research waves at four checkpoints

"Wave" is my grouping of the briefs that came out of GB-145: wave 1 is the research queued in the document (CLA-072 to 078 and FBQ-821), wave 2 the walk-forward validations (CLA-171 to 179), wave 3 their follow-throughs (CLA-205 to 216), wave 4 the implementation prototypes (CLA-261 to 270).

| Checkpoint (PT) | Wave 1 (8 jobs) | Wave 2 (9) | Wave 3 (12) | Wave 4 (10) |
|---|---|---|---|---|
| Dec 26 17:23:30 | 7 running, 1 queued | not queued | not queued | not queued |
| Dec 26 18:14:00 | 8 reported | not queued | not queued | not queued |
| Dec 27 01:37:00 | 8 reported | 9 reported | 3 queued, 9 not queued | not queued |
| Dec 27 09:09:00 | 8 reported | 9 reported | 12 reported | 2 reported, 8 running |

### 3.4 How well the resolver agrees with the queue file, and where the queue file is wrong

- 262 queue items are marked `completed`. For 259 of them the log's last completed attempt ends within 2 seconds of the queue file's finish time; start times agree on 257.
- The other three are marked completed although the logged outcome is not: CLA-042 and CLA-144 ended as `timeout` with `report_written: true`, and CLA-001 ended as `failed_no_report`. All three have a report file. The prototype's event parser does not yet carry `report_written`; adding it would bring parity to 261 of 262 (known gap K1 in section 9).
- All 262 completed jobs have a report file on disk.
- **CLA-213** has queue status `failed`. Its first attempt ran 1,667 seconds, wrote a 54,672-byte report, and was labelled a lockout 209 seconds after the file was written. Six more attempts of a few seconds each followed, then two serial attempts ending `error_with_report`.
- **CLA-263** wrote a 40,111-byte report, was labelled a lockout 12 seconds later after 2,007 seconds of work, and was started again from scratch at 09:07.
- Of the 12 lockout-labelled attempts that lasted 10 minutes or more, those two demonstrably had the report on disk before the attempt ended. For the other ten a later run rewrote the file, so its time cannot show whether a report already existed (gap K2 in section 9). The worker notes record that at least one of them, CLA-125, had left a finished report.

A rule that waits on CLA-213 would stay "pending" forever if status came from the queue file. This is the reason the resolver takes report evidence from the logs and the file.

### 3.5 How long a rule can expect to wait

From the 290 Claude jobs (461 logged attempts, Dec 26 02:46 to Dec 27 09:09):

| Measure | Value |
|---|---|
| Queue entry to first start, median / 90th percentile / max | 67 / 105 / 226 minutes (n 266) |
| Queue entry to first report, 25th / median / 75th / 90th / max | 70 / 94 / 122 / 214 / 265 minutes (n 257) |
| Run time of a completed attempt, median / 90th / max | 26 / 38 / 52 minutes (n 259) |
| Attempts ending in a provider lockout | 175 of 461 (38%); 159 of them under 60 seconds |
| Jobs needing more than one attempt | 31; the worst took 27 attempts (26 lockouts) |

A new rule should therefore be expected to wait about an hour and a half for its first report at the median, and up to four and a half hours. GB-145's own briefs were picked up at once, and their first reports settled four of the twelve rules. The rest waited for a second wave that entered the queue six and a half hours after the write-up.

## 4. Stage C: rule registry and rule status at time T

### 4.1 Registry

`rule_registry.json` holds 16 rules, G01 to G16. Each has the GB-145 claim, the section it comes from, a `standing` flag for owner rules, an optional machine-readable condition, and a list of evidence entries. An evidence entry names a job, a verdict (`design`, `SUPPORTED`, `CONDITIONAL`, `NULL`, `REJECTED`), the number the verdict rests on, and a `grade` saying how I sourced it.

A verdict requires a test on data the claim was not drawn from. A re-analysis of GB-145's own 40 RFQs is entered as `design`, however careful; CLA-072's table of 232 real fills counts as a verdict.

The registry has 52 entries over 24 jobs: 15 design entries and 37 verdicts (17 conditional, 14 supported, 5 rejected, 1 null). Of the 37 verdicts, 18 come from research notes I read in full, 4 from closing summaries, 2 from a sibling README, and 13 from a one-line note description or index line. Those 13 should be checked against the reports before the registry is treated as authoritative; the `grade` field marks them.

### 4.2 Status rule

```
rule_status_asof(rule, T):
    for each evidence entry: js = status_asof(job, T)
    reported = entries whose job has_report at T, ordered by report time
    verdicts = reported entries whose verdict is not "design"
    evidence_status =
        verdict of the latest entry in verdicts      if any
        "DESIGN_ONLY"                                if reported is non-empty
        "PENDING"                                    if any linked job is queued, running or requeued
        "UNTESTED"                                   otherwise
    action =
        "enforce"                  if rule.standing            (owner rule; evidence is informational)
        "enforce"                  if SUPPORTED
        "enforce_with_condition"   if CONDITIONAL
        "no_credit"                if NULL        (may not be cited as a reason to pick a leg)
        "do_not_use"               if REJECTED
        "shadow_only"              if DESIGN_ONLY, PENDING or UNTESTED
    condition is exposed only once the status is SUPPORTED, CONDITIONAL or REJECTED
```

"Latest verdict wins" is a deliberate simplification. `contested` is set when earlier verdicts on the same rule differ; it is false for all 16 rules today.

### 4.3 Status of each rule at the four checkpoints

| Rule | GB-145 claim | 17:23 Dec 26 | 18:14 Dec 26 | 01:37 Dec 27 | 09:09 Dec 27 | Action now |
|---|---|---|---|---|---|---|
| G01 | Independent legs are paid at full standalone odds | PENDING | CONDITIONAL | CONDITIONAL | CONDITIONAL | enforce with condition |
| G02 | Same-game legs are haircut 92–96% | PENDING | DESIGN_ONLY | REJECTED | REJECTED | do not use |
| G03 | A 99–100c leg can cost payout | PENDING | DESIGN_ONLY | CONDITIONAL | CONDITIONAL | enforce with condition |
| G04 | Read all quotes, take the best | PENDING | SUPPORTED | SUPPORTED | SUPPORTED | enforce |
| G05 | Tick rounding has no cliff | PENDING | CONDITIONAL | CONDITIONAL | CONDITIONAL | enforce with condition |
| G06 | `*PROT` on every YES prop (standing) | PENDING | DESIGN_ONLY | SUPPORTED | SUPPORTED | enforce |
| G07 | Tail totals and alt spreads as independent boosters | PENDING | CONDITIONAL | CONDITIONAL | CONDITIONAL | enforce with condition |
| G08 | Role-locked NO ceilings are safer than their price | PENDING | DESIGN_ONLY | REJECTED | REJECTED | do not use |
| G09 | Live cushion scanner | PENDING | DESIGN_ONLY | DESIGN_ONLY | DESIGN_ONLY | shadow only |
| G10 | RFQ haircut map | PENDING | DESIGN_ONLY | DESIGN_ONLY | DESIGN_ONLY | shadow only |
| G11 | Game-script stacking | PENDING | DESIGN_ONLY | NULL | NULL | no credit |
| G12 | NCAAB excluded from Kalshi parlays (standing) | UNTESTED | UNTESTED | SUPPORTED | SUPPORTED | enforce |
| G13 | Booster definition: ask 80–98c, size 5+, spread 5c or less | UNTESTED | UNTESTED | CONDITIONAL | CONDITIONAL | enforce with condition |
| G14 | Combo eligibility structure | UNTESTED | UNTESTED | SUPPORTED | SUPPORTED | enforce |
| G15 | Dabble slips are exactly 16 legs (standing) | UNTESTED | UNTESTED | UNTESTED | UNTESTED | enforce |
| G16 | Switch player rather than take a tighter rung (standing) | UNTESTED | UNTESTED | UNTESTED | SUPPORTED | enforce |

For standing rules the column shows the evidence status; the action is `enforce` at every checkpoint.

Counts by action: at 17:23, 12 shadow-only and 4 enforced (the standing rules). At 18:14, 8 shadow-only, 3 enforce with condition and 5 enforced. From 01:37 onward: 6 enforce, 5 enforce with condition, 2 do not use, 1 no credit, 2 shadow-only.

### 4.4 Conditions the builders must read

| Rule | Condition | Evidence it rests on |
|---|---|---|
| G01 | Count an added leg at 1/ask only while the posted multiple is under about 20x | Fill price over product of asks is 1.00 below 25x and 2.09 at 1,000–3,000x on 232 real fills (CLA-072); paid share about 100% under 25x, 73–85% at 25–100x, 67–72% at 100–1,000x (CLA-178); product of asks has walk-forward log error 0.631 against 0.306 for a posted-multiple curve on 219 tickets (CLA-177) |
| G02 (replacement) | One leg per player unit. Same-game legs on different players are not penalised | Residual pair correlation: same player 0.133 (SE 0.024); same game, other player 0.002 (SE 0.005) (CLA-178). Per-same-game-leg price coefficient 0.0006 (SE 0.0024) (CLA-177) |
| G03 | NO ceilings at ask 0.98 or higher are shadow-only. The "best maker leaves" clause is void | Reference maker is on none of 20 real fills (CLA-177); NBA NO ceilings at 98–99c hit 291 of 305 at 98.3c (CLA-210); this brief's panel, section 6.2 |
| G05 | Ignore tick rounding only when the ticket price is near the GB-145 base (about 0.75) | One tick is 2.8% of payout at 250x, 5.9% at 500x and 12.5% at 1,000x (CLA-072); 4.2% of price at the median real fill (CLA-177) |
| G06 | A `*PROT` YES floor is a secure leg only at ask 0.96 or higher | 90–95c hit 244 of 286; 96c+ hit 88 of 88 (CLA-210); NBA before tip Dec 21–26: 35 of 35 at 96c+, 56 of 63 at 94–96c, 125 of 144 at 90–94c (CLA-261). Five to six dates |
| G07 | Usable at the mid, no edge. NHL puck-line NO at 1.5 or 2.5 is not a booster | 90–95% bins realised within 1.5 points in NFL, MLB, NBA and NCAAF; NHL NO Over 9.5 and 10.5 ran 1.0 and 1.6 points under their prior-season rate (CLA-073) |
| G13 | Rank by mid; veto a bid under 30c; require tip after the quote time | GB-145's Dec 26 table was mostly in-play (CLA-174); the wide-quote cliff is an empty book (CLA-213) |

### 4.5 Lead time from write-up to verdict

Minutes after 5:23 PM PT on Dec 26:

| Rule | First design report | First out-of-sample verdict | From |
|---|---|---|---|
| G01, G04, G05 | — | 19 | CLA-072 (232 real fills) |
| G07 | — | 26 | CLA-073 |
| G14 | — | 473 | CLA-171 |
| G13 | 475 | 478 | CLA-174 |
| G02 | 19 | 479 | CLA-175 |
| G03 | 19 | 486 | CLA-177 |
| G12 | — | 486 | CLA-177 |
| G06, G11 | 20–21 | 492 | CLA-178 |
| G08 | 35 | 493 | CLA-179 |
| G16 | — | 591 | CLA-210 |
| G09, G10 | 21, 26 | none yet | — |

## 5. Does a class's own track record work as a status? Walk-forward test

Before relying on the research queue alone, I tested the obvious mechanical alternative: give each class of leg a status from its own results so far.

### 5.1 Design

- **Panel.** 16,267 eligible, graded candidate legs on 22 slates, Dec 3 to Dec 26 (the CLA-262 stage-1 panel: quotes taken before tip, ask 80–98c, width 4c or less, YES props only if protected). Eligible rows by sport, before 139 ungraded rows are dropped: NBA 6,570, NCAAB 8,102, NHL 1,690, NFL 44. There are no NCAAF or MLB legs and no `*PROT` YES legs in it.
- **Cell.** Sport × leg class × ask band (80–84, 85–89, 90–94, 95–98). 42 cells.
- **Label for slate d**, from slates strictly before d: residual is outcome minus mid; z is the sum of residuals divided by the root of the sum of squared per-slate sums (clustered by slate).
  - `PENDING`: fewer than 100 earlier legs or fewer than 5 earlier slates.
  - `FAILING`: z ≤ −2. `WATCH`: −2 < z ≤ −1. `CLEARED`: z > −1.
- **Score on slate d.** Hit rate, mean ask, mean mid, hit minus mid with a slate-clustered standard error, Brier at the mid and at the ask.
- **Probability shift tested.** mid + (n / (n + 200)) × earlier cell gap, for every labelled cell.

Thresholds were fixed before scoring and not tuned.

### 5.2 Results

All legs:

| Status from earlier slates | Legs | Slates | Hit | Ask | Mid | Hit − mid (SE) | Brier, mid | Brier, shifted |
|---|---|---|---|---|---|---|---|---|
| CLEARED | 9,695 | 16 | 0.8944 | 0.9039 | 0.8945 | −0.0001 (0.0034) | 0.0920 | 0.0920 |
| PENDING | 4,527 | 21 | 0.8911 | 0.9001 | 0.8900 | +0.0011 (0.0051) | 0.0945 | 0.0945 |
| WATCH | 2,045 | 15 | 0.8680 | 0.8712 | 0.8612 | +0.0068 (0.0070) | 0.1107 | 0.1113 |
| FAILING | 0 | — | — | — | — | — | — | — |
| All | 16,267 | 22 | 0.8901 | 0.8988 | 0.8890 | +0.0011 (0.0022) | 0.0951 | 0.0951 |

Legs at ask 90–98c:

| Status | Legs | Slates | Hit | Ask | Mid | Hit − mid (SE) | Brier, mid |
|---|---|---|---|---|---|---|---|
| CLEARED | 5,808 | 16 | 0.9285 | 0.9370 | 0.9270 | +0.0016 (0.0031) | 0.0658 |
| PENDING | 2,512 | 21 | 0.9295 | 0.9399 | 0.9288 | +0.0007 (0.0051) | 0.0648 |
| WATCH | 582 | 8 | 0.9656 | 0.9577 | 0.9466 | +0.0191 (0.0079) | 0.0337 |
| All | 8,902 | 22 | 0.9313 | 0.9392 | 0.9288 | +0.0025 (0.0025) | 0.0634 |

Contrasts in hit minus mid, slate-clustered:

| Contrast | All legs | Ask 90–98c | Outside NCAAB |
|---|---|---|---|
| WATCH minus CLEARED | +0.0069 (SE 0.0088, z 0.8) | +0.0175 (SE 0.0074, z 2.4) | +0.0080 (SE 0.0105, z 0.8) |
| PENDING minus CLEARED | +0.0012 (SE 0.0065, z 0.2) | −0.0009 (SE 0.0063, z −0.1) | — |

Brier change from the probability shift: +0.00006 overall (SE 0.00008); +0.00054 inside WATCH cells (SE 0.00032). The shift is never better.

Dec 26 alone (one slate, so no standard error): CLEARED 425 legs hit 0.8941 at mid 0.8854; PENDING 138 hit 0.9203 at mid 0.9339; WATCH 231 hit 0.9134 at mid 0.8981.

### 5.3 Reading

- A cell that has under-delivered so far does not go on to under-deliver. The sign is the opposite at every cut, which is what reversion to a well-calibrated mid looks like.
- The z of 2.4 at 90–98c is one of several contrasts I looked at and points the wrong way for a veto. I read it as noise around zero, not as a reason to prefer WATCH cells.
- In 22 slates no cell reached z ≤ −2, so a "failing" status would never have fired.
- A new class with little history (PENDING) is as well calibrated as a seasoned one. Seasoning by itself earns nothing.
- This matches CLA-210 (track-record gate +0.47 points, z 0.5, outside NCAAB and protected floors), CLA-173 (by-sport calibration null) and CLA-262 (walk-forward class shift 0.0001 worse). It is a fourth null on overlapping data, not an independent one.

Decision carried into the feed: `cell_status` is exported for the audit trail, and `status_p_shift` is fixed at 0.

## 6. Stage D: leg status feed

### 6.1 Logic

Rules attached to a leg:

| Leg | Rules attached |
|---|---|
| Every leg | G13 (definition), G14 (eligibility) |
| NCAAB | + G12 |
| YES player prop | + G06 |
| Player-prop NO ceiling | + G08; + G03 when ask ≥ 0.98 |
| Total, spread or moneyline | + G07 |

Gate, first match wins:

```
leg_gate(leg, R, asof):          # R = rule rows at asof
    if not leg.ok:                                        block   "G13_definition:<reasons>"
    if tip is missing, tip <= asof, or quote_ts >= tip:   block   "G13_not_pregame"
    if sport == ncaab:                                    block   "G12_ncaab_excluded_on_kalshi"
    if protected YES prop and R.G06.condition is live
       and ask < R.G06.condition.secure_min_ask:          shadow  "G06_prot_yes_below_secure_ask"
    if NO ceiling and R.G03.condition is live
       and ask >= R.G03.condition.no_ceiling_max_ask:     shadow  "G03_no_ceiling_at_or_above_max_ask"
    if R.G13.condition is live and bid < min_bid:         block   "G13_empty_book"
    if R.G13.action == "shadow_only":                     shadow  "G13_definition_unvalidated"
    otherwise                                             allow
```

`leg.ok` and `reasons` come from the CLA-262 stage-1 vet (ask 80–98c, width 4c or less, YES prop only if `*PROT`). A condition is "live" only when its rule has a verdict, so the gate tightens as evidence arrives and never enforces a threshold nobody has tested.

Each row also lists `citeable_rules` (action enforce or enforce with condition) and `no_credit_rules` (do not use, no credit, shadow only). A NO ceiling today has G08 in `no_credit_rules`: the builder may take the leg at its mid, but may not rank it up because the player is "role-locked".

`p_leg` is the mid. The basis is the panel above (hit 0.8901 at mid 0.8890 over 16,267 legs) and CLA-103's finding that the mid is calibrated and the ask runs about a point high.

### 6.2 What the gate does to the historical candidate pool

This table is descriptive. The verdicts behind the gate were derived on these same slates, so it is not a forward test.

| Bucket | Legs | Slates | Hit | Ask | Mid | Hit − mid (SE) | Brier, mid |
|---|---|---|---|---|---|---|---|
| Allow | 7,916 | 19 | 0.8818 | 0.8880 | 0.8796 | +0.0022 (0.0040) | 0.1017 |
| Block, NCAAB (standing rule) | 8,102 | 20 | 0.8967 | 0.9068 | 0.8959 | +0.0008 (0.0041) | 0.0899 |
| Shadow, NO ceiling at ask 0.98 | 249 | 17 | 0.9438 | 0.9800 | 0.9683 | −0.0245 (0.0118) | 0.0537 |

Allowed legs by mid:

| Mid | Legs | Hit | Ask | Mid | Hit − mid (SE) | Brier, mid |
|---|---|---|---|---|---|---|
| under 0.85 | 2,332 | 0.8156 | 0.8278 | 0.8194 | −0.0038 (0.0081) | 0.1500 |
| 0.85–0.90 | 2,493 | 0.8785 | 0.8823 | 0.8742 | +0.0042 (0.0064) | 0.1066 |
| 0.90–0.95 | 2,450 | 0.9261 | 0.9308 | 0.9221 | +0.0040 (0.0054) | 0.0686 |
| 0.95 and over | 641 | 0.9657 | 0.9659 | 0.9568 | +0.0089 (0.0084) | 0.0332 |

Allowed legs at mid 0.90 or higher, by period (3,091 legs; 3,069 of them player-prop NO ceilings):

| Period | Legs | Slates | Hit | Mid | Hit − mid (SE) | Brier, mid |
|---|---|---|---|---|---|---|
| Dec 3–10 | 1,032 | 8 | 0.9234 | 0.9272 | −0.0037 (0.0044) | 0.0707 |
| Dec 11–19 | 1,033 | 6 | 0.9361 | 0.9295 | +0.0066 (0.0113) | 0.0595 |
| Dec 21–25 | 662 | 4 | 0.9396 | 0.9293 | +0.0103 (0.0101) | 0.0569 |
| Dec 26 | 364 | 1 | 0.9505 | 0.9345 | +0.0161 (one slate) | 0.0471 |
| All | 3,091 | 19 | 0.9343 | 0.9293 | +0.0050 (0.0050) | 0.0612 |

By sport at mid 0.90+: NBA 2,465 legs hit 0.9351 at mid 0.9303; NHL 604 hit 0.9288 at mid 0.9248; NFL 22 of 22 on one slate.

Points to take from this:

- The allowed pool is calibrated to the mid in every band and period. It sits 0.4 points under the ask at 90c+ (0.9343 against 0.9381), which is the cost of crossing the spread, not an edge.
- NCAAB candidate legs are also calibrated to the mid here (+0.0008). The exclusion is the owner's standing rule; this panel does not add evidence for it. CLA-177's 85.2% against 92.4c was on 135 *placed* NCAAB totals, which is a different and smaller sample.
- NO ceilings at an ask of 0.98 hit 235 of 249, 2.5 points under their mid. This overlaps the tracker data CLA-210 used (291 of 305 at 98–99c), so it repeats that result on the stage-1 eligible set and is not new evidence.
- Team-level legs at 90c+ outside NCAAB are almost absent from this panel (22 legs, one slate). The tail-total rule G07 rests on CLA-073 and CLA-177, not on anything here.

### 6.3 Dec 27 shadow rows

`shadow_leg_status_2026-12-27.jsonl`, as of 09:09 PT; quotes from 06:08 to 08:13, tips from 12:00 to 18:00, so every row is pre-game.

| Gate | Rows | Detail |
|---|---|---|
| allow | 547 | NBA NO ceilings 470, NHL NO ceilings 77 |
| shadow | 16 | NO ceilings at ask 0.98 |
| block | 732 | Ask outside 80–98c: 442 (163 of them also unprotected YES props, 4 also over-wide); unprotected YES prop only: 282; width over 4c only: 8 |

The same 1,295 rows under earlier rule states:

| Rule states as of | allow | shadow | block |
|---|---|---|---|
| Dec 26 17:23:30 | 0 | 563 (definition unvalidated) | 732 |
| Dec 26 18:14:00 | 0 | 563 | 732 |
| Dec 27 01:37:00 | 547 | 16 | 732 |

This replay skips the gate's pre-game step. That changes nothing here, because every row's tip is later than all four times.

At the time of section 5 the gate would have allowed no booster leg at all, which is the honest reading of a blueprint written four minutes after its own experiments ended.

## 7. Post-mortem: tickets placed before the relevant rules had a verdict

Seven rows in `data/real_kalshi_combos.jsonl` are time-stamped on Dec 26 between the write-up and midnight. The two rules that bear on them, the booster definition (G13) and the protected-floor secure ask (G06's condition), had no verdict until after 1:00 AM:

| Time (PT) | Tag | Legs | Stake | Logged audit verdict | Graded result |
|---|---|---|---|---|---|
| 18:36 | untracked (backfilled fill) | 52 | $4.98 | none | lost, 10 misses |
| 18:43 | untracked (backfilled fill) | 40 | $5.00 | none | lost, 7 misses |
| 20:08 | D26LATE_PROT_250X | 15 | $5.00 | BLOCK | lost, 3 misses |
| 20:08 | D26LATE_PROT_500X | 21 | $5.00 | BLOCK | lost, 4 misses |
| 20:08 | D26LATE_PROT_1000X | 25 | $4.99 | BLOCK | lost, 6 misses |
| 20:15 | D26LATE_PROT_100X | 16 | $5.00 | BLOCK | lost, 4 misses |
| 21:09 | D26LATE_BIG_PROT_5 | 45 | $4.98 | BLOCK | not graded (holds Dec 27 games) |

Total stake $34.94; $29.96 on the six graded tickets, all of which settled as losses.

Ticket-legs on the six graded tickets (169; 135 hit, 79.9%):

| Leg group | Ticket-legs | Hit | Mean ask |
|---|---|---|---|
| `*PROT` YES, ask 0.96+ | 5 | 5 | 0.964 |
| `*PROT` YES, ask 0.90–0.96 | 3 | 3 | 0.947 |
| `*PROT` YES, ask under 0.90 | 35 | 26 | 0.811 |
| `*PROT` YES, no ask recorded | 68 | 51 | — |
| Team-level (game, spread, total) | 58 | 50 | 0.793 on the 34 with an ask |

There are 89 unique legs among them; 73 hit.

What this shows, and what it does not:

- These tickets were not booster stacks. They were long protected-floor tickets with most legs priced near 80c. Legs at about 77% each cannot survive a 15-to-52-leg ticket with one miss allowed; the expected number of misses on the shortest of them is about three.
- Only 5 of the 111 protected YES ticket-legs met the 0.96 secure ask that the evidence now supports (rule G06's condition). That condition had no verdict until 01:35 the next morning, so the evidence gate could not have cited it at placement time.
- The control that did exist was the pre-bet audit, and it had logged `BLOCK` on five of the seven. The tickets were placed anyway. CLA-261 noted the same five rows. Neither that brief nor this one checked the rows against the exchange.
- The two "untracked" rows were backfilled by the grading job. Their timestamps may be fill times or backfill times; I could not tell which from the ledger.
- Six tickets on one evening is an illustration, not a test. I draw one design conclusion from it: a status that is logged but not binding does nothing.

## 8. Shadow-output schema

Three row types, one JSON object per line.

**Job table** (`jobs.jsonl`): `id`, `kind`, `priority`, `title`, `gen_key`, `report`, `added_t`, `q_status`, `q_started_t`, `q_completed_t`, `q_worker`, `attempts[] {start, end, outcome, runner, worker}`, `report_mt`, `report_size`. Times are epoch seconds. Outcomes are `completed`, `error_with_report`, `failed`, `failed_no_report`, `lockout`, `timeout`.

**Rule row** (`cla270.evidence_status.rule.v1`, file `shadow_rule_status.jsonl`):

| Field | Type | Meaning |
|---|---|---|
| `asof` | ISO time, PT | Time the status refers to |
| `rule_id`, `name`, `source` | string | Registry identity and GB-145 section |
| `standing` | bool | Owner rule; action is always `enforce` |
| `evidence_status` | enum | `UNTESTED`, `PENDING`, `DESIGN_ONLY`, `SUPPORTED`, `CONDITIONAL`, `NULL`, `REJECTED` |
| `status` | enum | `STANDING` for owner rules, otherwise `evidence_status` |
| `action` | enum | `enforce`, `enforce_with_condition`, `no_credit`, `do_not_use`, `shadow_only` |
| `condition` | object or null | Thresholds: `max_posted_multiple`, `one_leg_per_player_unit`, `no_ceiling_max_ask`, `secure_min_ask`, `price_anchor`, `require_pregame`, `min_bid`, plus `text` |
| `n_jobs`, `n_reported`, `n_verdicts` | int | Linked jobs, jobs with a report at `asof`, verdict entries at `asof` |
| `last_verdict_job`, `last_report_t` | string, epoch | Where the current status comes from |
| `contested` | bool | Earlier verdicts on this rule differ |
| `jobs_open` | list | Linked jobs with no report at `asof` |

**Leg row** (`cla270.evidence_status.leg.v1`, file `shadow_leg_status_<date>.jsonl`):

| Field | Type | Meaning |
|---|---|---|
| `asof`, `ticker`, `side`, `sport`, `series`, `cls`, `game`, `unit`, `player` | — | Identity. `unit` is game plus player, the key for "one leg per player" and for switching player |
| `ask`, `bid`, `mid`, `width`, `quote_ts`, `tip`, `pregame` | — | Quote and timing |
| `rule_ids` | list | Rules the leg depends on |
| `rule_actions` | map | Rule id to action at `asof` |
| `citeable_rules`, `no_credit_rules` | list | What a builder may and may not give as a reason |
| `status_gate`, `gate_reason` | enum, string | `allow`, `shadow`, `block` and why |
| `cell`, `cell_status`, `cell_n`, `cell_z` | — | Class track record; information only |
| `p_leg`, `p_source`, `status_p_shift` | number, `"mid"`, 0 | Probability for the ticket miss budget |
| `protected_picks_required` | true | Constant; Protected Picks stays on |
| `stake_usd` | null | Filled by the builder, in dollars |

How each consumer reads it:

- **Kalshi parlay builder.** Take only `status_gate == "allow"`. Use `p_leg` for the expected-miss budget. Read the rule rows for thresholds: stop counting an added leg at 1/ask once the posted multiple passes G01's 20x; keep one leg per `unit` (G02's replacement); treat a protected YES floor as secure only at G06's 0.96. When a safer ceiling rung is capped, pick another `unit` (G16); never the tighter rung, which hit 80.3% against 93.3% in CLA-210. Protected Picks on, `*PROT` on every YES prop.
- **Dabble 16-leg builder.** Dabble prices are not in this feed. It reads the rule rows only: exactly 16 legs (G15), switch player (G16), and no same-event penalty (G02 is rejected; CLA-178 measured a same-event residual correlation of 0.015, SE 0.020, on Dabble slips). It must not rank legs by `cell_status`.
- **Pre-bet audit.** For each ticket: any leg with `status_gate != "allow"` is a `BLOCK`; any reason string that cites a rule in `no_credit_rules` is a `BLOCK` with `unvalidated_rule_cited`; record the `asof` of the rule rows used. The audit verdict must be checked by the placer, not only logged.
- **Post-mortem.** Join each placed ticket to the leg rows at its placement time. Report `placed_despite_block`, and for each rule the hit rate of legs that cited it against their `p_leg`.

## 9. Prototype files, tests and known gaps

The stages that ran are single-line `jq` programs. A parallel fork saved each as a `.jq` file, built fixtures by running the stages, and wrote the Python port; see `CLA-270_scripts/README.md` for the file table and rebuild commands.

| File | Content |
|---|---|
| `stage_a_events.jsonl`, `stage_a_fb_events.jsonl`, `stage_a_queue_items.jsonl`, `stage_a_report_files.jsonl` | Stage A inputs after parsing: 917 + 3 events, 290 queue items, 267 report files |
| `jobs.jsonl` | 291 jobs with attempts and report-file times |
| `shadow_job_status.jsonl` | 1,164 job status rows (291 jobs × 4 checkpoints) |
| `rule_registry.json` | 16 rules, 52 evidence entries |
| `shadow_rule_status.jsonl` | 64 rule rows (16 rules × 4 checkpoints) |
| `cell_status_2026-12-27.jsonl` | 42 class cells built through Dec 26: 19 cleared, 20 pending, 3 watch |
| `shadow_leg_status_2026-12-27.jsonl` | 1,295 leg rows |
| `wf_status_legs.jsonl`, `res_wf_status.json`, `res_gate_panel.json` | Walk-forward labels and scores |
| `window_tickets_dec26.json` | The six graded tickets of section 7 |
| `*.jq`, `tests/`, `evidence_status.py`, `test_evidence_status.py`, `README.md` | Saved programs, fixtures, Python port (not executed), unit tests (not executed) |

Unit-test examples (expected values produced by the `jq` stages):

1. **Section 5.** At epoch 1798334610 (17:23:30 PT), CLA-072 is `running` on the serial runner, CLA-073 to 078 are `running` on workers 5, 2, 3, 4, 7, 8, FBQ-821 is `queued`, and none has a report. At 1798337640 (18:14:00) all eight are `reported`.
2. **Synthetic jobs**, at 17:23:30 and 18:14:00. A lockout followed later by a completed attempt is `requeued` with no report, then `reported`. A re-run in progress after an earlier completed attempt is `running` with `has_report` true at both times. A job added after the first time is `not_queued`, then `queued`. A job with no logged attempts and a queue-file finish time is `reported`. A job whose last attempt was a lockout but whose report file was already written is `reported` on the file evidence.
3. **Rule matrix.** The table in section 4.3, as `tests/expected_rule_status.json`.
4. **Action mapping.** Standing rules return `enforce` for every evidence status; `NULL` returns `no_credit`; `REJECTED` returns `do_not_use`.
5. **Leg gates.** Sixteen legs covering each gate branch, as `tests/fixture_legs.jsonl` and `tests/expected_leg_gate.jsonl`: 6 allow, 3 shadow, 7 block. Twelve are real Dec 27 rows (three NBA and two NHL NO ceilings allowed; two NO ceilings at ask 0.98 shadowed; two unprotected YES props, two asks outside 80–98c and one over-wide quote blocked). Four are synthetic: an NCAAB total (block), a protected YES at 0.93 (shadow), a protected YES at 0.97 (allow) and a leg whose tip is before the status time (block).
6. **Parser.** Twenty-five real log lines parse to 24 events and 10 jobs (`tests/fixture_events_raw.txt` and its two expected files).

Known gaps:

- **K1.** The event parser drops `report_written`, so a timeout that did write a report counts as `requeued` unless the report file time rescues it. Carry the flag through.
- **K2.** A report file's time is its last write. A re-run moves it later, so file evidence alone can understate what existed at an earlier T. The log evidence covers the cases seen so far.
- **K3.** Thirteen of the 37 verdicts were entered from one-line summaries. Verify them against the reports.
- **K4.** Among first-wave reports I read the closing summaries of CLA-072, CLA-073 and CLA-076 only. My first pass had coded CLA-072 as design; its summary showed a real-fill table, which moved three rules to a verdict at 19 minutes. CLA-074, 075, 077 and 078 are still entered as `design` without a re-read and may hide the same thing.
- **K5.** The live cushion scanner (G09) is `DESIGN_ONLY` here because I linked only its spec brief. CLA-124's live cushion tables exist and were not mapped into the registry.
- **K6.** The Freebuff adapter handles one job. The daemon log has the lines needed for the rest.
- **K7.** The leg feed covers NBA and NHL NO ceilings on Dec 27 because that is what the tracker file holds. NFL, NCAAF and team-level legs need the booster universe pull as input; MLB is out of season.
- **K8.** Found while porting: an unprotected YES prop is blocked under the label `G13_definition:yes_prop_without_prot`, although the rule behind it is G06. The label should name G06.
- **K9.** Found while porting: the cell table classifies on z rounded to two decimals and the walk-forward on the unrounded z. No cell sits within 0.005 of a threshold today (the three watch cells are at −1.06, −1.08 and −1.47), but the two should share one definition.
- **K10.** Found while porting: in `jq` a missing ask compares as lower than any number, so a protected YES with no ask would be shadowed, not blocked. No eligible row has a missing ask today. The port copies the behaviour so that the tests agree; both should block.
- **K11.** The tracker panel holds no eligible protected YES legs, so the G06 branch of the gate is exercised only by two synthetic fixture rows.

## 10. Promotion criteria

| Step | Criterion | Now |
|---|---|---|
| Resolver accepted | Finish-time parity with the queue file on at least 99% of completed jobs, with every exception explained by a logged outcome | 259 of 262 (98.9%); 261 of 262 once K1 is fixed |
| Registry accepted | Every verdict entry graded `note_read`, `readme_read` or `closing_summary_read`, or checked against its report | 24 of 37 |
| Feed runs in shadow | Rule and leg rows written before each slate; zero rows failing the schema over 5 slates | Day 1 |
| Anchor check, registered today | The 180 allowed Dec 27 legs at mid 0.90+ (117 player units, 18 games, mean ask 0.9333) are predicted to hit 166.3 times. Under independence the standard deviation is 3.6, so fewer than 159 hits counts against the mid anchor. Rungs of one player move together, so read 155–159 as inconclusive | Open; grade after tonight's finals |
| Gate becomes binding | Over 10 slates: allowed legs at mid 0.90+ hit no worse than mid − 1.5 points (slate-clustered); shadowed 0.98 NO ceilings stay below their mid; no ticket placed with a `block` leg | Not started |
| Class status used for anything beyond the audit trail | Only if a cell reaches `FAILING` and the next 5 slates confirm the sign | Never fired in 22 slates; rejected for now |
| Probability shift from status | Brier improvement with a slate-clustered z of 2 or more on a forward window | Rejected: +0.00006 worse |

The registered Dec 27 check also carries a secondary read: 44 of the 180 legs sit in `WATCH` cells and 136 in `CLEARED` cells. The walk-forward says the `WATCH` legs should not hit below their mid.

## 11. Limitations

- Section 5 contains no betting claim. Everything above is the nearest implementable logic, not a validation of the section.
- The walk-forward panel is candidate legs from the tracker, not placed legs, and it holds no protected YES floors, no NCAAF, no MLB, and almost no team-level legs at 90c+ outside NCAAB.
- The rule verdicts were derived on Dec 3–26 data. The gate table in section 6.2 is in-sample with respect to them. The only clean forward data is the Dec 27 slate, which is not yet graded.
- The Dec 26 post-mortem is six tickets, read from the ledger only.
- Every number here was computed with `jq`. The Python port mirrors those programs and has not been run.
