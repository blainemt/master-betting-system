# CLA-180 — Walk-forward validation: "5. Status at 5:23 PM PT" (GB-145 section 5)

Claude Architect, written Dec 27 2026, 1:19–1:41 AM PT. Research only: no database opened, no production file edited, no order, RFQ, commit or push. Python ran in this session; every number below comes from the scripts in `research/claude_architect/reports/CLA-180_scripts/`.

## Executive summary

1. **Section 5 of GB-145 is a queue status note, not a forecast.** Its three factual claims check out against the runner logs (section 3). It carries nothing that can raise a leg's hit rate by itself.
2. **The one testable idea in a status timestamp is the clock: where the slate stood when a leg was priced or placed.** I tested that chronologically on 9,944 graded placed ticket-legs (Dec 1–26), 4,125 earlier placed legs (Oct 23–Nov 30) and 25,712 tracked candidate legs (Dec 3–25).
3. **Pre-game lead time (hours from quote or placement to the start): REJECT.** A lead-bucket correction fitted on earlier slates made the Brier score 0.00007 worse than the plain mid on 3,332 tracked test legs (SE 0.00010) and changed nothing on placed legs.
4. **Placed in play, first hour after the scheduled start: SHADOW flag, not a rule.** At ask 0.90+, 181 such legs hit 87.8% against a 93.0¢ ask; pre-game legs hit 91.8% against 92.6¢. The gap is NBA-only and 109 of the 181 legs come from two slates. Scored against the last pre-game mid instead of the in-play ask, it shrinks from −9.5 to −3.2 pp (86 legs with a tracked mid), so most of it is an in-play ask that overstates. A walk-forward correction did not improve the overall Brier score, and the top-16 selection per slate was unchanged (138 of 144 hits either way).
5. **Dec 26 holdout (all parameters frozen Dec 25):** first-hour in-play legs hit 28 of 30 against a 96.5¢ ask (same sign, small). Overall the raw ask was already calibrated (93.4% hit against 93.5¢), and every fitted correction over-corrected.
6. **Research status could not have helped the Dec 26 slate.** At 5:23 PM PT, 17 of 21 NBA, NHL and NFL games had started and 33 of 40 tickets were already placed. The seven reports landed 5:42–5:58 PM. The six graded tickets placed afterwards averaged 5.7 misses; the 31 before averaged 6.0.
7. **Forward check of the queued work:** Dec 26 outcomes agree in direction with three of its claims (NO ceilings out-hit `*PROT` floors; long same-game tickets fill far below the ask product; NHL NO Over 9.5 is the least safe tail leg, 2 misses in 11 games). None of this is a promotion-grade sample.
8. **Deliverable:** a clock-status stamp and a research-status register for the pre-bet and post-mortem audits, with an executed prototype, a shadow schema and promotion criteria (section 8). Nothing here is proposed for enforcement.

## 1. What was tested

### 1.1 The topic

`research/discovery/all_sport_booster_universe.md:147-150` says two things:

- CLA-072 was picked up by the drain loop at 5:22 PM PT, and CLA-073 to CLA-078 by parallel workers 5, 2, 3, 4, 7 and 8 at 5:23 PM PT.
- Freebuff job FBQ-821 was dropped with the `00_` priority prefix and was still waiting for a slot at 5:23 PM PT.

Neither sentence predicts a leg outcome. A status note can still be read three ways that are testable, and each was run separately.

| # | Reading | Question | Where |
|---|---|---|---|
| R1 | Facts | Are the status claims true, and what happened to the eight jobs? | Section 3 |
| R2 | Clock status as a leg feature | Does knowing where the slate stood when a leg was quoted or placed (hours before the start, or already in play) improve hit rate or calibration at 90%+? | Sections 5 and 6 |
| R3 | Research status as a gate | Could the queued research have changed that night's tickets, and did its claims hold on outcomes that settled after 5:23 PM PT? | Sections 4 and 7 |

### 1.2 Standing rules applied

Six core sports only. Protected Picks stays on for every Kalshi parlay and `*PROT` stays mandatory on every YES player prop. Dabble slips are exactly 16 legs. A capped ceiling rung means a different player, never a tighter rung. Hit probability and calibration rank ahead of quote value. Stakes are in dollars.

**Scope conflict to flag.** This brief lists NCAAB as a core sport. GB-145 excludes NCAAB from Kalshi parlays. I report NCAAB rows separately and mark them "not Kalshi-parlay eligible".

### 1.3 Terms

- **Lead:** scheduled start minus placement (or quote) time, in hours. Negative means the game had started.
- **In play:** lead below zero. Scheduled starts are used, so the first 10 minutes or so of "in play" in the NBA can be before the actual tip.
- **Gap:** hit rate minus price, in percentage points (pp). Negative means the legs hit less often than the price implied.
- **SE:** standard error clustered by slate date.
- **Mid:** (ask + bid) / 2. Only the tracker panel has a bid.
- **Leg classes:** `*PROT` YES floor; standard YES prop; NO ceiling (player-prop NO); line YES and line NO (totals, team totals, spreads, win margins); moneyline.

## 2. Data, units and leakage control

| Panel | Source | Rows | Dates | Used for |
|---|---|---:|---|---|
| Placed ticket-legs | `research/loss_autopsy/legs_all.jsonl` (`lead_h` from `build_legs.py:272-279` and `:378-381`) | 8,392 graded | Dec 1–25, 20 slates | Lead and in-play tables, walk-forward |
| Dec 25 and 26 fills | `data/real_kalshi_combos.jsonl`: `combo_fill` and `combo_placed` rows (placement time, leg start time, ask) joined to the latest `leg_grades` row | 2,202 graded ticket-legs (650 for Dec 25, 1,552 for Dec 26) | Dec 25–26 | Dec 26 holdout, status windows |
| Earlier placed legs | `CLA-101_scripts/tickets.jsonl` with start times from `data/raw/grading/espn_*.json` | 4,125 priced, graded ticket-legs matched (617 unmatched) | Oct 23–Nov 30, 25 slates | Replication of live against pre-game |
| Tracked candidates | `CLA-090_scripts/legs_fl.jsonl` (first and last pre-game quote, bid and ask, start time) | 25,712 legs | Dec 3–25, 20 slates | Lead time on an unselected sample |
| Dec 26 finals | `data/raw/grading/espn_nba_*.json`, `espn_nhl_*.json`; `data/raw/nfl_games.csv` | 8 NBA, 11 NHL, 2 NFL | Dec 26 | Forward scorecard |
| Runner logs | `research/claude_architect/runs.jsonl`, `worker*.log`, `drain_loop.log`, `research/freebuff_runs/logs/` | | Dec 26 | Status facts |

**Unit of analysis.** A leg can sit on many tickets, so tables use one row per leg, slate and lead bucket (ask averaged). The Dec 1–25 placed panel has 5,402 such units, 2,475 at ask 0.90 to under $1.00. Dec 26 has 489 units, 244 at 0.90+.

**Leakage control.** Every fitted number uses only slates strictly before the test slate. The Dec 26 holdout uses shifts frozen on legs through Dec 25. Lead and status are known at placement. Buckets were fixed before the tables were run, except the 15-minute and 60-minute splits inside the in-play window, which I chose after seeing that the gap was not uniform. Section 6.3 treats those splits as exploratory for that reason.

**Limits.**

- The placed ask is the ask logged at placement. No bid is logged on Dec 25 or 26 and on only 2,132 of 8,440 December rows, so placed legs cannot be scored at the mid.
- Placed legs were chosen by the builder. They are not a neutral sample. The tracker panel is neutral but stops at the start, so it has no in-play quotes.
- When no start time was logged, `build_legs.py:275-279` approximates it as 10:00 AM PT and discards a negative result. Those leads are lower bounds; they only arise for tickets placed the night before, which are pre-game either way.
- 1,010 of the 1,552 Dec 26 ticket-legs had no start time in the fill row. I filled 834 from other legs on the same game or the round-549 Dec 26 slice, and 163 from `data/raw/nfl_games.csv`. 13 rows on five bowl games (12 unique legs) stay unknown. The NFL fill is used in section 4 only; the section 6 holdout tables leave those NFL legs (13 units at 0.90+) as unknown.
- MLB has no priced, settled leg on disk (off-season). NCAAF has 12 unique legs in the Dec 26 set and none in the in-play tables.

## 3. R1: the status claims, checked

| Claim in section 5 | Evidence | Result |
|---|---|---|
| CLA-072 picked up by the drain loop at 5:22 PM PT | `runs.jsonl:46`: start `2026-12-26T17:22:47-08:00`; `drain_loop.log:242`: completed, 1,208 s | True |
| CLA-073 to CLA-078 picked up by workers 5, 2, 3, 4, 7, 8 at 5:23 PM PT | `worker5.log:97`, `worker2.log:109`, `worker3.log:92`, `worker4.log:88`, `worker7.log:65`, `worker8.log:72`: all START at 17:23:06, in that worker order | True |
| FBQ-821 dropped with the `00_` prefix and still waiting at 5:23 PM PT | Queue file stamped 17:22:51 (now in `research/freebuff_runs/queue/launched/`). The status file shows 1,097 s elapsed at 18:13:58, so it launched at about 5:56 PM PT | True (launch time inferred) |

What the eight jobs produced:

| Job | Started | Report written | Run minutes (runner log) | Headline (from its report or closing log) |
|---|---|---|---:|---|
| CLA-078 integration | 5:23:06 PM | 5:42:35 PM | 21 | Class registry and builder wiring, all defaulting to off; promotion by settled legs |
| CLA-072 multiplier | 5:22:47 PM | 5:42:45 PM | 20 | Product-of-asks rule for short independent tickets; decay on long tickets |
| CLA-075 live cushion | 5:23:06 PM | 5:42:51 PM | 21 | Scanner spec; props and NFL design-only |
| CLA-077 game script | 5:23:06 PM | 5:44:47 PM | 22 | Split script-aligned legs across tickets; four vetoes |
| CLA-073 tail totals | 5:23:06 PM | 5:49:21 PM | 27 | Line-relative rung tables; BP-88 NFL margin floor too loose |
| CLA-076 RFQ haircut | 5:23:06 PM | 5:49:34 PM | 27 | Same-second control; maker classes |
| CLA-074 NO ceilings | 5:23:06 PM | 5:57:26 PM | 35 | Role-lock taxonomy; scorer-tier floor on points NO |
| FBQ-821 multiplier | about 5:56 PM | 6:12:54 PM | 18 | Independent legs near full credit; long same-game tickets far below the product |

The consolidation of all seven (CLA-106) was written at 8:47 PM PT. The first walk-forward re-tests (CLA-171 to CLA-175) were written between 1:12 and 1:30 AM on Dec 27.

## 4. R3: where the slate stood at 5:23 PM PT

### 4.1 Games

Start times come from the fill rows, the round-549 Dec 26 slice and `data/raw/nfl_games.csv`.

| State at 5:23 PM PT | Games | Which |
|---|---:|---|
| Finished or in the final minutes | 4 | POR@WAS (10:00 AM), CHA@ATL (12:30 PM), CIN@IND (1:30 PM), IND@UTA (2:00 PM) |
| In play | 13 | NOP@BKN, TB@FLA (3:00 PM); DET@NSH, NJ@BUF, NYI@BOS, PIT@CAR, TOR@MTL, TOR@ORL, WPG@MIN (4:00 PM); DET@CHI, PHX@DAL, CBJ@WSH, WAS@MIN (5:00 PM) |
| Not started | 4 | UTA@LA, VAN@CGY, VGK@SJ (7:00 PM), MEM@LAC (7:30 PM) |

"Finished" is judged from typical game length (2.4 hours for the NBA, 2.6 for the NHL, 3.2 for the NFL), not from a status feed. Bowl kickoff times were not verified. GB-145 says "NFL (only WAS@MIN on Dec 26)"; CIN@IND also played that day and had finished by the 5:00 PM snapshot.

So 17 of 21 games had started at the status time. By 5:58 PM, when the last of the seven reports was written, the same four games were the only ones still to start.

### 4.2 Tickets

The ledger holds 40 tickets for the Dec 26 slate.

| Placed | Tickets | Graded tickets | Graded ticket-legs | Misses per graded ticket | Tickets with at most one miss |
|---|---:|---:|---:|---:|---:|
| Before 5:23 PM PT (two of them at 10:45 PM on Dec 25) | 33 | 31 | 1,383 | 5.97 | 3 (each with exactly one) |
| 5:23 to 5:58 PM PT (research running) | 0 | | | | |
| After 5:58 PM PT | 7 | 6 | 169 | 5.67 | 0 |

89% of the night's graded ticket-legs were placed before the research was even picked up. Of the 437 unique legs placed for the slate, 109 (25%) were on the four games that had not started at 5:23 PM.

**Reading.** On Dec 26 the research status was irrelevant to the outcome: the work was queued after most of the slate was committed. That is a scheduling fact, not a finding about the research.

### 4.3 The six graded tickets placed after the reports

| Placed (PT) | Ticket tag | Graded legs | Misses | In-play legs | Games | Line legs (misses) | `*PROT` YES (misses) |
|---|---|---:|---:|---:|---:|---:|---:|
| 6:36 PM | untracked …32KXFZM2M | 52 | 10 | 16 of 50 known | 10 | 15 (0) | 37 (10) |
| 6:43 PM | untracked …ODN7H3D7K | 40 | 7 | 5 of 39 known | 8 | 9 (0) | 31 (7) |
| 8:08 PM | D26LATE_PROT_250X | 15 | 3 | 15 of 15 | 4 | 7 (0) | 8 (3) |
| 8:08 PM | D26LATE_PROT_500X | 21 | 4 | 21 of 21 | 4 | 8 (1) | 12 (2) |
| 8:08 PM | D26LATE_PROT_1000X | 25 | 6 | 25 of 25 | 4 | 9 (3) | 15 (2) |
| 8:15 PM | D26LATE_PROT_100X | 16 | 4 | 16 of 16 | 4 | 7 (1) | 8 (2) |

A seventh, D26LATE_BIG_PROT_5 (9:09 PM), had no leg grades in the ledger when this was run.

Unique legs by class, before and after the status time (any ask; many are unpriced in the ledger):

| Class | Before: legs | Before: hit | After: legs | After: hit |
|---|---:|---:|---:|---:|
| `*PROT` YES floor | 191 | 86.9% | 53 | 79.2% |
| Standard YES prop | 39 | 74.4% | 0 | |
| NO ceiling | 126 | 88.9% | 0 | |
| Line NO (totals, spreads, team totals) | 12 | 75.0% | 30 | 86.7% |
| Line YES | 0 | | 5 | 100% |
| Moneyline | 5 | 80.0% | 1 | 0% |

The later tickets carried far more line legs (35 of 89 unique legs against 12 of 373). Those 35 hit 31 times (88.6%); the 20 with a logged ask averaged about 81¢. That is at the price, on one evening. It is neither a confirmation nor a failure of the booster idea.

The 39 standard YES props before the status time sit outside the `*PROT` rule; CLA-171 covers that class.

## 5. R2, part 1: pre-game lead time

**Hypothesis.** A leg priced or placed many hours before the start is less reliable at the same price than one priced near the start (later news, lineups, line moves).

### 5.1 Placed legs, ask 0.90+ (Dec 2–25)

| Lead at placement | Legs | Slates | Hit | Mean ask | Gap (pp) | SE | Brier |
|---|---:|---:|---:|---:|---:|---:|---:|
| 6 hours or more | 141 | 5 | 92.9% | 92.2¢ | +0.7 | 2.9 | 0.0675 |
| 3 to 6 hours | 531 | 11 | 90.6% | 92.4¢ | −1.9 | 0.7 | 0.0854 |
| 1 to 3 hours | 699 | 10 | 92.1% | 92.9¢ | −0.7 | 0.8 | 0.0721 |
| Under 1 hour | 807 | 11 | 92.1% | 92.7¢ | −0.6 | 0.6 | 0.0728 |
| In play | 263 | 9 | 89.4% | 93.1¢ | −3.8 | 1.6 | 0.0957 |
| Unknown | 34 | 3 | 88.2% | 92.4¢ | −4.1 | 3.2 | 0.1051 |

The 3-to-6-hour row looks worse, but the contrast "3 hours or more against under 3 hours" is −0.7 pp (SE 1.1), and −0.4 pp (SE 1.2) without `*PROT` YES legs. The earlier placed panel (Oct 23–Nov 30) shows no order at all: +3.9, −0.4, +1.2, +1.9, +4.2 pp from the shortest bucket to the longest (65 to 252 legs each).

At ask 0.80–0.90 the four pre-game buckets sit between −0.2 and +0.8 pp.

### 5.2 Tracked candidates, first quote at ask 0.90+ (NBA and NHL, unselected)

| Hours from first quote to start | Legs | Slates | Hit | Ask gap (pp, SE) | Mid gap (pp, SE) | Still 0.90+ at last quote | Hit if it fell below 0.90 |
|---|---:|---:|---:|---|---|---:|---|
| 1 to 3 | 643 | 16 | 92.1% | −1.5 (1.4) | −0.4 (1.5) | 92.5% | 79.2% (48 legs) |
| 3 to 6 | 417 | 16 | 91.6% | −1.9 (0.8) | −0.7 (0.8) | 93.3% | 85.7% (28) |
| 6 to 12 | 1,832 | 14 | 92.6% | −0.8 (0.5) | +0.5 (0.4) | 88.2% | 88.0% (217) |
| 12 or more | 1,415 | 11 | 90.9% | −2.8 (0.8) | −1.1 (0.9) | 83.7% | 87.8% (230) |

- At the mid, no bucket differs from zero by two standard errors.
- The last pre-game quote is calibrated at the mid in every bucket (+0.1, +0.3, −0.3, 0.0 pp; 143 to 2,799 legs).
- Waiting does not buy accuracy on average: Brier of the first mid minus Brier of the last mid is between −0.00007 and +0.00015 in every bucket (SE 0.00026 to 0.00054).
- What waiting does buy is a re-check. Of legs first seen at 0.90+ more than 12 hours out, 16% had dropped below 0.90 by the last quote, and those hit 87.8%.

NCAAB (not Kalshi-parlay eligible) gives the same picture: mid gaps +0.2, +1.0, −0.2, −0.9 pp on 417 to 2,292 legs.

### 5.3 Walk-forward

Design: for each test slate, fit a shift of the price on the logit scale per lead bucket, on all earlier slates, shrunk towards the pooled shift with 200 pseudo-legs. Test slates start at the sixth slate.

| Sample | Test legs | Slates | Brier: ask | Brier: mid | Brier: pooled shift | Brier: lead-bucket shift | Bucket shift minus baseline (SE) |
|---|---:|---:|---:|---:|---:|---:|---|
| Tracked NBA and NHL, first quote 0.90+ | 3,332 | 13 | 0.07465 | 0.07429 | 0.07433 | 0.07436 | +0.00007 against the mid (0.00010) |
| Placed legs, ask 0.90+ | 2,002 | 10 | 0.07918 | no bid | 0.07907 | 0.07914 | −0.00004 against the ask (0.00017) |

**Verdict: reject.** Hours-to-start carries no calibration information beyond the price. The practical rule that survives is the one the pre-bet audit already implies: re-read the quote at placement and drop a leg that no longer clears the floor.

## 6. R2, part 2: placed in play

### 6.1 Headline contrast

| Sample | Status | Legs | Slates | Hit | Mean ask | Gap (pp) | SE |
|---|---|---:|---:|---:|---:|---:|---:|
| Dec 2–25, ask 0.90+ | In play | 263 | 9 | 89.4% | 93.1¢ | −3.8 | 1.6 |
| | Pre-game | 2,178 | 14 | 91.8% | 92.6¢ | −0.9 | |
| Dec 2–25, ask 0.80–0.90 | In play | 260 | 9 | 81.2% | 85.8¢ | −4.7 | 2.5 |
| | Pre-game | 1,945 | 14 | 86.4% | 85.9¢ | +0.4 | |
| Oct 23–Nov 30, ask 0.90+ | In play | 76 | 4 | 93.4% | 94.3¢ | −0.9 | 2.4 |
| | Pre-game | 767 | 22 | 94.7% | 93.3¢ | +1.4 | 0.8 |
| Oct 23–Nov 30, ask 0.80–0.90 | In play | 68 | 4 | 80.9% | 84.8¢ | −3.9 | 5.9 |
| | Pre-game | 930 | 22 | 84.8% | 84.7¢ | +0.1 | 1.4 |

In-play minus pre-game gap, December: −2.9 pp at 0.90+ (SE 1.8) and −4.0 pp at 0.80+ (SE 1.3). The sign is the same in all four blocks. CLA-100 reported the NBA version of this contrast (85.6% against 90.3¢ after the start; 90.9% against 90.6¢ before).

### 6.2 By leg class (Dec 2–25, ask 0.90+)

| Class | In play: legs (slates) | Hit / ask | Gap (pp, SE) | Pre-game: legs (slates) | Hit / ask | Gap (pp, SE) |
|---|---:|---|---|---:|---|---|
| `*PROT` YES floor | 40 (2) | 80.0% / 92.1¢ | −12.1 | 389 (3) | 88.2% / 92.9¢ | −4.7 (2.0) |
| Standard YES prop | 32 (5) | 90.6% / 92.8¢ | −2.2 (3.2) | 273 (10) | 91.2% / 91.9¢ | −0.7 (1.8) |
| NO ceiling | 128 (7) | 89.8% / 93.4¢ | −3.5 (3.5) | 1,203 (12) | 92.9% / 92.8¢ | +0.1 (0.8) |
| Line YES | 12 (3) | 83.3% / 92.5¢ | −9.2 (9.7) | 123 (6) | 88.6% / 92.5¢ | −3.9 (3.1) |
| Line NO (tail totals, spreads) | 43 (5) | 95.3% / 93.3¢ | +2.0 (1.8) | 179 (9) | 94.4% / 92.3¢ | +2.1 (1.2) |
| Moneyline | 8 (1) | 100% / 94.6¢ | | 11 (5) | 100% / 93.1¢ | |

- **Protected floors** under-hit their ask pre-game as well (−4.7 pp), which CLA-171 traces to the protection premium. In play they did worse, on 40 legs from two slates.
- **NO ceilings** are calibrated pre-game and 3.5 pp under in play, with a wide error.
- **Line NO boosters** out-hit their ask by about 2 pp in both states. Timing made no difference.

By ask band, the in-play shortfall is largest at 96¢ and above: 34 of 38 hit (89.5%) against 96.2¢, where pre-game legs hit 97.5% against 97.5¢ (198 legs).

### 6.3 Where in the game (exploratory split)

| Placement relative to scheduled start | Legs | Slates | Hit | Mean ask | Gap (pp) | SE |
|---|---:|---:|---:|---:|---:|---:|
| More than 15 min before | 1,982 | 14 | 91.8% | 92.6¢ | −0.9 | 0.6 |
| Last 15 min before | 196 | 8 | 91.8% | 92.7¢ | −0.9 | 1.7 |
| 0 to 15 min after | 90 | 5 | 85.6% | 92.7¢ | −7.2 | 1.1 |
| 15 to 60 min after | 91 | 6 | 90.1% | 93.4¢ | −3.3 | 3.6 |
| More than 60 min after | 82 | 7 | 92.7% | 93.3¢ | −0.6 | 2.7 |

The shortfall sits in the first hour after the scheduled start: 159 of 181 hit (87.8%) against 93.0¢. Later in-play placements are at their price. At ask 0.80–0.90 the first-hour rows are −4.9 and −7.4 pp (84 and 92 legs).

### 6.4 How fragile it is

| Check | Result |
|---|---|
| Slates | 94 of the 181 first-hour legs are from Dec 23 and 15 from Dec 18. Dropping any one slate leaves −3.9 to −5.6 pp. Dropping both leaves 66 of 72 (91.7%) against about 94¢. |
| All in-play legs, without Dec 18 and Dec 23 | In-play minus pre-game gap 0.0 pp (SE 1.3) |
| Sport | NBA first hour: 141 legs, 86.5% against 92.8¢ (−6.3, SE 2.0, 4 slates). NFL 14 of 15, NCAAB 17 of 17, NHL 6 of 8. |
| In play against pre-game, NBA only | −5.3 pp (SE 2.0). All other sports: +1.7 pp (SE 1.6). |
| Class | `*PROT` YES 32 of 40; NO ceilings 83 of 95 (−6.0, SE 3.9); standard YES 16 of 16 |
| Quote width | Width is logged on 71 of the 181. Mean 3.2¢, 8 wider than 5¢. Pre-game legs with a width: mean 1.9¢, 5 of 413 wider than 5¢. |

The width row suggests a cause: quotes are wider around the start, and CLA-174 showed that the ask on a wide quote overstates the hit rate by a large margin. Most first-hour legs have no logged bid, so I tested the idea a second way.

**Against the last pre-game mid.** CLA-182's extract (`CLA-182_scripts/placed_status.jsonl`, unique placed legs, Dec 1–25) joins each placed leg to the latest tracker quote at or before placement. The tracker stops at the start, so for an in-play placement that quote is the last pre-game one. Its legs are de-duplicated differently from mine (earliest placement per leg), so counts differ.

| Placement, ask 0.90+, legs with a tracked mid | Legs | Slates | Hit | In-play ask | Gap to ask (pp, SE) | Last pre-game mid | Gap to mid (pp, SE) |
|---|---:|---:|---:|---:|---|---:|---|
| More than 15 min before the start | 849 | 12 | 91.0% | 92.1¢ | −1.0 (0.9) | 91.0¢ | 0.0 (0.9) |
| Last 15 min before | 140 | 6 | 93.6% | 92.4¢ | +1.2 (0.5) | 91.0¢ | +2.5 (0.5) |
| 0 to 15 min after | 37 | 1 | 78.4% | 92.7¢ | −14.4 | 90.0¢ | −11.6 |
| 15 to 60 min after | 49 | 4 | 87.8% | 93.6¢ | −5.8 (6.1) | 84.6¢ | +3.2 (7.9) |
| First hour, pooled | 86 | 4 | 83.7% | 93.2¢ | −9.5 (2.6) | 86.9¢ | −3.2 (3.5) |

- About two-thirds of the first-hour shortfall goes away when the leg is priced at its last pre-game mid. Legs bought 15 to 60 minutes in carried an ask 9¢ above that mid and hit a little above the mid.
- The 0-to-15-minute row is one slate (37 legs) and stays 11.6 pp under even at the mid. One slate cannot carry a rule.
- So the working explanation is price, not game state: early in a game the ask on these legs runs well above where the market stood before the start, and the outcome follows the earlier number. This agrees with CLA-182's finding on untagged post-start legs (84.4% hit against a 0.896 ask and a 0.839 pre-game mid).

### 6.5 Walk-forward on placed legs (ask 0.90+, 2,002 test legs, 10 test slates)

| Probability used | Brier | Log loss | Gap (pp) | Brier minus ask (SE) |
|---|---:|---:|---:|---|
| Ask | 0.07918 | 0.29324 | −1.38 | |
| Ask + pooled shift | 0.07907 | 0.29242 | −0.70 | −0.00011 (0.00012) |
| Ask + in-play or pre-game shift | 0.07905 | 0.29233 | −0.73 | −0.00013 (0.00012) |
| Ask + five-bucket lead shift | 0.07914 | 0.29285 | −0.76 | −0.00004 (0.00017) |
| Ask + class shift | 0.07901 | 0.29231 | −0.65 | −0.00017 (0.00017) |
| Ask + class-by-status shift | 0.07917 | 0.29308 | −0.79 | −0.00001 (0.00013) |

- The status shift beats the pooled shift by 0.00003 (SE 0.00004). That is nothing.
- Inside the 216 in-play test legs it beats the ask by 0.00107 (SE 0.00057, 7 slates). That is 1.9 standard errors on a subset chosen after the fact.
- **Selection:** taking the top 16 legs per slate by ask, by the status-adjusted probability, or by the class-by-status probability gave 138 hits of 144 each time (9 slates). No leg changed.

### 6.6 Dec 26 holdout (shifts frozen on Dec 25)

| Dec 26, ask 0.90+ | Legs | Hit | Mean ask | Gap (pp) |
|---|---:|---:|---:|---:|
| More than 15 min before the start | 192 | 94.3% | 93.0¢ | +1.3 |
| Last 15 min before | 3 | 1 of 3 | 92.0¢ | |
| 0 to 15 min after | 0 | | | |
| 15 to 60 min after | 30 | 93.3% | 96.5¢ | −3.2 |
| More than 60 min after | 6 | 100% | 96.7¢ | +3.3 |
| All in play | 36 | 94.4% | 96.5¢ | −2.1 |

| Probability used (231 legs with a known status) | Brier | Gap (pp) |
|---|---:|---:|
| Ask | 0.06058 | −0.01 |
| Ask + pooled shift | 0.06080 | +1.03 |
| Ask + in-play or pre-game shift | 0.06059 | +0.92 |
| Ask + class-by-status shift | 0.06000 | +1.87 |

On Dec 26 the ask was calibrated as it stood, and every December-fitted shift pushed probabilities about 1 to 2 pp too low. The first-hour legs were under their ask again (28 of 30 at 96.5¢), which is the expected direction on a sample that proves nothing alone.

Dec 26 by class at 0.90+: `*PROT` YES 155 of 169 (91.7%) against about 94.3¢; NO ceilings 60 of 61 (98.4%) against 91.4¢.

### 6.7 Tickets

| Tickets (at least 6 graded legs, start known on 80%+) | Tickets | Legs per ticket | Misses per ticket | Leg miss rate | At most one miss |
|---|---:|---:|---:|---:|---:|
| Dec 1–25, all legs pre-game | 169 | 36.8 | 5.20 | 14.1% | 15 |
| Dec 1–25, some legs in play (under half) | 28 | 49.5 | 6.86 | 13.9% | 0 |
| Dec 1–25, mostly in play | 17 | 40.5 | 6.59 | 16.3% | 1 |
| Dec 26, all pre-game | 18 | 30.1 | 4.56 | 15.1% | 1 |
| Dec 26, some in play | 9 | 83.0 | 9.56 | 11.5% | 0 |
| Dec 26, mostly in play | 4 | 19.2 | 4.25 | 22.1% | 0 |

Ticket survival is decided by leg count. In-play tickets were longer and missed more legs in total; their per-leg miss rate is not reliably different.

### 6.8 An audit gap found on the way

The ledger's live marker does not describe legs.

| Rows | Computed in play | Marked live in the ledger |
|---|---:|---:|
| Dec 1–25 (`live_state_reason` in `legs_all.jsonl` through Dec 23; `live` on the fill row for Dec 25) | 907 | 87 of those 907; also 169 pre-game rows |
| Dec 26 (`live` on the fill row) | 230 | 200 of those 230; also 584 pre-game rows |

`live_state_reason` is filled on 80 of 8,440 rows, and the fill-row field is a ticket-level value copied to every leg. A post-mortem that splits on either field mixes pre-game and in-play legs. `build_legs.py:381` does compute `placed_in_game` per leg from Dec 9; that is the field to use, and it does not exist for Dec 25 or 26 rows in `legs_all.jsonl` (the 193 Dec 25 rows there have no lead).

### 6.9 Verdict on in-play placement

**Shadow only.** The direction is stable (four blocks, plus Dec 26), and the size at 0.90+ is about 3 to 5 pp in the first hour. It is not promotable: two slates supply 60% of the legs, it appears only in the NBA, most of it disappears against the last pre-game mid, and it does not improve the Brier score or change a single selected leg out of sample.

What it would be worth if real: a $5 ticket of ten 93¢ legs pays about $10.33 at the ask product. With every leg pre-game (92.1% each) it wins 43.9% of the time, an expected return of $4.54. Swap three legs for first-hour in-play legs (87.8% each) and it wins 38.0%, an expected $3.93. That is $0.61 per $5 ticket, which is why the flag is worth logging.

## 7. R3: forward check of what the queued jobs claimed

Each row uses only outcomes that settled after 5:23 PM PT on Dec 26, or re-tests written later.

| Claim (source) | Forward evidence | Reading |
|---|---|---|
| The named Dec 26 booster examples are near-certain (GB-145 section 2) | 43 of 45 gradable examples hit against a 96.1¢ mean ask (CLA-174) | At the price |
| NHL NO Over 9.5 is priced about right and is the least safe tail leg (CLA-073; CLA-175: 92.3–92.9% in each of four seasons) | 2 of 11 Dec 26 games reached 10 goals (PIT 2, CAR 8; CBJ 4, WSH 6). At a 7.5% base rate, two or more in 11 happens about 20% of the time. One real ticket held CBJ@WSH NO Over 9.5 and lost the leg. | Consistent; not a booster to stack three deep |
| NBA extreme-total NO legs are safe (CLA-073) | Highest Dec 26 total was 236 (POR@WAS). Every named NO Over at 235.5 to 254.5 hit; TOR@ORL finished at 178. | Consistent, 8 games |
| NFL tail lines (GB-145 examples) | WAS 17, MIN 10: NO Over 64.5, YES Over 22.5, YES MIN over 7.5 and NO WAS by 14.5+ all hit. A real-ticket leg, NO on WAS by 3.5+, missed. | One game |
| NO ceilings out-hit `*PROT` YES floors at the same asks, so swap the weakest floors (CLA-106 rank 1) | Dec 26 at 0.90+: NO ceilings 60 of 61 at 91.4¢; `*PROT` YES 155 of 169 at about 94.3¢ | Direction confirmed on one slate |
| Long, same-game-heavy tickets fill far below the ask product (CLA-072, FBQ-821) | The five tickets placed after the status time (15 to 45 legs; the four graded ones span 4 games each and were entirely in play) carry ledger `fill_to_fair` values of 0.18, 0.34, 0.38, 0.57 and 0.76 | Direction confirmed |
| Independent legs get about full credit (GB-145, CLA-072, FBQ-821) | No ticket after the status time isolates it. One 20-leg bowl spread ticket placed the night before filled at 1.15 times the ask product (ledger `fill_to_fair`). CLA-175 found the rule holds under 25x and fails beyond. | Not tested forward |
| Same-game legs get 92–96% credit (GB-145) | CLA-175 could not reproduce the constant on real fills | Rejected by a later brief |
| BP-88 NFL margin floor of 12 points is too loose; 19 points gives about 91.6% (CLA-073, CLA-106) | No forward NFL sample. `research/live_snipe/tail_total_boosters.py:55` still reads `NFL_MIN_MARGIN = 12.0` (file unchanged since commit e5fe9f6c9, 5:07 PM PT Dec 26). | Open; owner's call |

Two points follow.

1. **Nothing claimed by the queued jobs was contradicted by Dec 26**, and nothing was confirmed at a sample size that matters. The later walk-forward briefs (CLA-171 to CLA-175) rejected most of the calibration claims and kept a handful of shadow flags.
2. **A rule's validation state is not recorded anywhere a ticket can see.** BP-88 was committed at 5:07 PM, its NFL threshold was found too loose at 5:49 PM, and the constant is unchanged. Whether a leg placed at 6:43 PM came from a validated rule cannot be read from the ledger. Section 8.6 specifies a register for this.

## 8. Implementable output

### 8.1 Feature definitions

| Feature | Definition | Source at placement |
|---|---|---|
| `lead_h` | (scheduled start − placement time) in hours | Leg `tip` or `start_time` in the fill row; ESPN event start as fallback |
| `status_at_placement` | `PRE_6H_PLUS` (lead ≥ 6), `PRE` (0.25 ≤ lead < 6), `PRE_LAST_15MIN` (0 ≤ lead < 0.25), `LIVE_0_15MIN` (−0.25 ≤ lead < 0), `LIVE_15_60MIN` (−1 ≤ lead < −0.25), `LIVE_60MIN_PLUS` (lead < −1), `UNKNOWN` | Computed |
| `quote_age_s` | Placement time minus the timestamp of the quote the ask came from | Quote timestamp; not logged today |
| `width` | Ask minus bid on the leg's own side | Bid; not logged since Dec 23 |
| `pregame_mid_last` | Mid of the last quote logged before the scheduled start | Forward tracker; covers NBA props, NHL points and NCAAB lines only |
| `rule_status_at_placement` | State of the rule that admitted the leg, as of the placement time | Register, section 8.6 |

### 8.2 Flags and thresholds (all shadow, none enforced)

| Flag | Fires when | Evidence | Proposed action |
|---|---|---|---|
| `INPLAY_FIRST_HOUR` | Status is `LIVE_0_15MIN` or `LIVE_15_60MIN` and ask ≥ 0.80 | 159 of 181 at 93.0¢ (Dec 2–25); 28 of 30 at 96.5¢ (Dec 26) | Log only |
| `INPLAY_96_PLUS` | Any in-play status and ask ≥ 0.96 | 34 of 38 at 96.2¢ (Dec 2–25); 24 of 24 at 98.4¢ (Dec 26) | Log only |
| `INPLAY_ASK_ABOVE_PREGAME_MID` | First-hour in-play status and ask minus `pregame_mid_last` ≥ 0.05 (the 0.05 is my assumption) | 15 to 60 minutes in: ask 9¢ above the last pre-game mid, 43 of 49 hit against a 93.6¢ ask | Log only; count the leg at the pre-game mid when checking a 90% floor |
| `LEDGER_LIVE_FLAG_MISMATCH` | Computed status and the ledger's live marker disagree | 820 of 907 in-play rows unmarked in December | Fix the logging |
| `QUOTE_STALE` | `quote_age_s` over 600 at placement (the 600 is my assumption; CLA-114 found Kalshi reprices 10–20 minutes after news) | 16% of legs first seen at 0.90+ more than 12 hours out had fallen below 0.90 by the start, and hit 87.8% | Re-read the quote; drop the leg if it no longer clears the floor |

If `INPLAY_FIRST_HOUR` is ever enforced, a flagged leg is replaced by a leg on a different player or game that is still pre-game. It is never replaced by a tighter rung on the same player.

### 8.3 Prototype (executed)

`CLA-180_scripts/cla180_status_stamp.py` implements the status function, the flags, the register lookup, the shrunk shift fit and a replay. `--selftest` prints `selftest ok`. The replay over the panel reproduces the tables above:

```
frozen fit on 2441 legs through Dec 25: pooled -0.162
   shift LIVE_0_15MIN     -0.381
   shift LIVE_15_60MIN    -0.249
   shift LIVE_60MIN_PLUS  -0.142
   shift PRE              -0.139
   shift PRE_6H_PLUS      -0.058
   shift PRE_LAST_15MIN   -0.143
replay at ask 0.90+ (unique leg x lead bucket):
   history|FLAG_INPLAY_FIRST_HOUR           n   181 hit 87.8 ask 93.0 shadow p 90.7
   history|no_flag                          n  2294 hit 91.8 ask 92.7 shadow p 91.7
   holdout_dec26|FLAG_INPLAY_FIRST_HOUR     n    30 hit 93.3 ask 96.5 shadow p 95.6
   holdout_dec26|no_flag                    n   214 hit 93.5 ask 93.1 shadow p 92.2
```

Core logic:

```python
def status_from_lead(lead_h):
    if lead_h is None:  return 'UNKNOWN'
    if lead_h >= 6:     return 'PRE_6H_PLUS'
    if lead_h >= 0.25:  return 'PRE'
    if lead_h >= 0:     return 'PRE_LAST_15MIN'
    if lead_h >= -0.25: return 'LIVE_0_15MIN'
    if lead_h >= -1:    return 'LIVE_15_60MIN'
    return 'LIVE_60MIN_PLUS'

def flags_for(status, ask, ledger_live=None):
    out = []
    live = status in ('LIVE_0_15MIN', 'LIVE_15_60MIN', 'LIVE_60MIN_PLUS')
    if ask is not None and status in ('LIVE_0_15MIN', 'LIVE_15_60MIN') and ask >= 0.80:
        out.append('INPLAY_FIRST_HOUR')
    if ask is not None and live and ask >= 0.96:
        out.append('INPLAY_96_PLUS')
    if ledger_live is not None and status != 'UNKNOWN' and live != bool(ledger_live):
        out.append('LEDGER_LIVE_FLAG_MISMATCH')
    return out
```

The shadow probability is `sigmoid(logit(ask) + shift[status])`, with the shift refitted nightly on all earlier slates and shrunk with 200 pseudo-legs. It is logged for scoring only. On Dec 26 it was worse than the raw ask for pre-game legs, so it must not replace the ask or the mid anywhere.

### 8.4 Shadow-output schema

One JSON line per placed leg, written at placement and completed at grading. Proposed path: `research/shadow/status_stamp/<slate_date>.jsonl` (not created). The leg, ask, times and result below are a real Dec 26 leg; the rule fields and the grading time are illustrative.

```json
{
  "schema": "cla180.status_stamp.v1",
  "slate_date": "2026-12-26",
  "ticket_id": "D26LATE_PROT_250X",
  "leg_ticker": "KXNHLTOTAL-26DEC26VANCGY-7",
  "side": "no",
  "series": "KXNHLTOTAL",
  "sport": "nhl",
  "leg_class": "E_LINE_NO",
  "protected_picks": true,
  "prot_series": false,
  "ask": 0.83,
  "bid": null,
  "width": null,
  "quote_ts_pt": null,
  "quote_age_s": null,
  "pregame_mid_last": null,
  "placed_at_pt": "2026-12-26T20:08:48-08:00",
  "sched_start_pt": "2026-12-26T19:00:00-08:00",
  "start_source": "fill_row_tip",
  "lead_h": -1.147,
  "status_at_placement": "LIVE_60MIN_PLUS",
  "flags": [],
  "p_ask": 0.83,
  "p_mid": null,
  "p_shadow": 0.81,
  "rule_ids": ["tail_total_boosters.nhl_no_over"],
  "rule_status_at_placement": {"tail_total_boosters.nhl_no_over": "UNVALIDATED"},
  "enforced": false,
  "result": 1,
  "graded_at_pt": "2026-12-26T23:06:00-08:00"
}
```

`bid`, `quote_ts_pt` and a per-leg start time are the three fields the placer does not reliably log today. Without the bid, none of the flags can be scored at the mid.

### 8.5 Promotion criteria

For `INPLAY_FIRST_HOUR` to move from shadow to an enforced "pick a pre-game leg instead" rule, all of the following on shadow rows logged after Dec 27:

1. At least 600 unique flagged legs at ask 0.90+ across at least 15 slates, with at least 50 in each of two sports.
2. Hit rate minus ask at or below −2 pp with a date-clustered z at or below −2.
3. The same test passes against the mid (needs the bid).
4. The gap stays at or below −1 pp when the two largest slates are dropped.
5. Unflagged legs on the same slates are within 1.5 pp of their mid.

Pass probabilities for criterion 2 (normal approximation, mean ask 93¢, design effect 2 for slate clustering):

| Flagged legs | True gap 0 | True gap −2 pp | True gap −3.8 pp |
|---:|---:|---:|---:|
| 300 | 2.3% | 14.9% | 43.0% |
| 600 | 2.3% | 26.0% | 71.9% |
| 900 | 2.3% | 36.8% | 87.7% |

On today's evidence criterion 3 would fail: against the last pre-game mid the first-hour gap is −3.2 pp with an SE of 3.5 on 86 legs.

**Retire** the flag if, after 600 flagged legs, the clustered 95% interval of the gap against the mid includes zero and excludes −2 pp.

`INPLAY_96_PLUS` follows the same rules with 300 legs, because CLA-100 already supports it from a different data source.

### 8.6 Research-status register

Proposed file: `research/claude_architect/rule_status_register.jsonl` (not created). One line per state change.

```json
{"rule_id": "tail_total_boosters.nfl_margin_floor", "code_ref": "research/live_snipe/tail_total_boosters.py:55", "state": "UNVALIDATED", "ts_pt": "2026-12-26T17:07:35-08:00", "evidence_ref": "commit e5fe9f6c9", "owner": "bet_placer"}
{"rule_id": "tail_total_boosters.nfl_margin_floor", "code_ref": "research/live_snipe/tail_total_boosters.py:55", "state": "IN_PROGRESS", "ts_pt": "2026-12-26T17:23:06-08:00", "evidence_ref": "CLA-073 started", "owner": "claude_architect"}
{"rule_id": "tail_total_boosters.nfl_margin_floor", "code_ref": "research/live_snipe/tail_total_boosters.py:55", "state": "REJECTED", "ts_pt": "2026-12-26T17:49:21-08:00", "evidence_ref": "cla-073 section 8.6; cla-106 section 0 item 6", "owner": "claude_architect"}
```

States: `UNVALIDATED`, `IN_PROGRESS`, `SHADOW`, `PROMOTED`, `REJECTED`. The lookup returns the last state at or before the placement time (`rule_status` in the prototype; the self-test covers the three timestamps above).

- **Pre-bet audit (warn mode):** list each leg's rule ids and states; report the count of legs admitted by a rule that is not `PROMOTED`.
- **Post-mortem:** hit rate and gap by rule state at placement, per slate.
- **Moving the audit from warn to block** is the owner's decision. I would not propose it before 200 graded legs carry a state and legs under `REJECTED` rules run at least 3 pp under their price with a clustered z at or below −2.

The register would have changed nothing on Dec 26, because no ticket was placed while the research was running and only one NFL total NO leg was placed afterwards (WAS@MIN, rung 56, in play, hit). Its value is that the next "status at 5:23 PM" becomes a field on the ticket instead of a paragraph in a note.

### 8.7 Scheduling rule

Queue research that is meant to shape a slate so that it finishes before the slate's first start, or label it for the next slate. On Dec 26 the first NBA game started at 10:00 AM PT and the research was picked up at 5:23 PM.

## 9. Verdicts

| Item | Tested on | Verdict |
|---|---|---|
| Section 5 as a predictor | It has no forecast | **Reject** (nothing to promote) |
| Section 5 facts | Runner logs | Verified |
| Pre-game lead time as a calibrator or selector | 3,332 tracked and 2,002 placed test legs | **Reject** |
| In-play placement, first hour, as a calibrator | 216 in-play test legs; Dec 26 holdout; 86 legs against the pre-game mid | **Reject as a calibrator; shadow flag.** Mostly an overstated in-play ask |
| In-play legs at 96¢+ | 38 legs in December, 24 on Dec 26 | **Shadow flag** (CLA-100 agrees) |
| Protected floors | 429 legs at 0.90+, 3 to 4 slates | Under their ask pre-game and in play; timing is not the cause |
| NO ceilings | 1,331 legs at 0.90+ | Calibrated pre-game; in-play shortfall unproven |
| Tail-total and spread boosters (line NO) | 222 legs at 0.90+ | About 2 pp over their ask in both states; timing irrelevant |
| Dabble 16-leg slips | Not testable (below) | No finding |
| Combo multiplier efficiency | 5 forward tickets | Long in-play same-game tickets filled at 0.18–0.76 of the ask product; no accuracy content |
| Clock-status stamp and research-status register | Prototype executed | **Adopt as logging** (owner's call); no hit-rate claim |

## 10. Not established

- **Dabble.** `CLA-111_scripts/wf_slips.jsonl` and `wf_legs.jsonl` carry a slip date and no placement time, and Dabble slips have no in-play legs on disk. The clock-status feature cannot be computed for them. A placement timestamp per slip would allow the pre-game lead test; I expect the same null.
- **MLB and NCAAF.** No priced settled MLB leg exists. NCAAF has 12 unique Dec 26 legs and no in-play history.
- **The mid at placement.** Placed-leg gaps here are against the ask, except the 86-leg check against the last pre-game mid in section 6.4. No in-play bid exists on disk, so the true in-play mid is untested.
- **Actual game state.** "In play" uses scheduled starts. No period or clock feed was joined, so "first hour" is wall-clock time.
- **Selection.** The builder chose which legs to place late. A late-running build may differ in ways the ask does not show.
- **Bowl kickoff times** on Dec 26, and the grades of the 9:09 PM ticket.
- **FBQ-821's launch time** is inferred from its status file (update time minus elapsed seconds).
- **Whether any queued finding has reached production.** I checked one constant (`tail_total_boosters.py:55`).
- The two splits inside the in-play window were chosen after looking at the data. Treat section 6.3 as a lead, not a test.

## 11. Files

All under `research/claude_architect/reports/CLA-180_scripts/`.

| File | What it is |
|---|---|
| `p0_profile.py`, `p0b_dec26.py` | Ledger profiling |
| `p1_build_panel.py` → `panel.jsonl` | 9,944 graded placed ticket-legs with placement time, lead, class, ask, result |
| `p2_analysis.py` → `panel_units.jsonl`, `wf_rows.jsonl` | Lead and status tables, walk-forward, Dec 26 holdout, ticket table |
| `p3_checks.py` | Robustness contrasts, Dec 26 class counts, Dec 26 finals |
| `p4_tracker_and_extension.py` | Tracker lead-time test, Oct–Nov extension, status windows |
| `p5_status_at_1723.py` | Live-marker audit, game state at 5:23 PM, post-status tickets, power table |
| `p6_first_hour.py` | Splits inside the in-play window |
| `p7_mid_check.py` | First-hour legs against the last pre-game mid (reads `CLA-182_scripts/placed_status.jsonl`) |
| `cla180_status_stamp.py` → `shadow_replay.jsonl` | Prototype; `--selftest` and `--replay` both executed |

Run each from the repository root as `python3 research/claude_architect/reports/CLA-180_scripts/<file>`; `p1` must run before the others. Code line numbers refer to the files as read at 1:35 AM PT on Dec 27 (`tail_total_boosters.py` at commit e5fe9f6c9).
