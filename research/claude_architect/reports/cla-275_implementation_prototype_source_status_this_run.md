# CLA-275 — Implementation Prototype: Source status this run

Claude Architect report, 2026-12-27 (run 09:29–10:06 AM PT). Shadow research only: no bets, no RFQs, no production code changed, no database opened. Stakes in every output are $0.00.

## Executive summary

- **What the topic is.** "Source status this run" is a section heading of the Dec 24 discovery scout file. It lists which web sources answered that day and makes no betting claim. The leg-level reading (is each input behind a leg fresh and usable at decision time?) was validated in CLA-182 and CLA-209 and prototyped in jq by the sibling brief CLA-272, which finished while this run was under way.
- **What this brief adds.** The first *executed* Python implementation: `source_status.py` with 22 passing unit tests, a walk-forward replay, and shadow files for today's slate. CLA-272's Python port was never run; its jq output was used here as an independent reference and the two agree on all 32,773 history legs (0 field mismatches).
- **The gate works as a filter of wrong inputs, not as a predictor.** One hour before start, allowed legs hit 83.6% against an 83.0c mid (29,716 legs, 20 slates); the mid is calibrated in every price band and beats the ask and the production `cal_p` on Brier.
- **Two blocks have content.** (1) Legs bought after the scheduled start with no live label hit 84.7% against an 89.3c ask (229 placed legs, 8 slates, −4.5 points, SE 1.8). (2) Empty-book legs (bid under 30c, 8c+ wide) asked 95.3c, carried a production `cal_p` of 83.6% and hit 49.6% (127 legs, about 50% in each of four date folds). No empty-book leg has been placed so far.
- **Everything else is telemetry again.** Model age, quote width, recent price drops and logger gaps: 11 of 12 walk-forward cell shifts made Brier worse than the raw mid; the twelfth gained 0.00001.
- **The injury label predicts voids, not misses.** NBA players listed Day-To-Day or Questionable an hour before start voided in 17 of 47 player-games against 13 of 1,334 unlisted. One listed player cuts the chance that all 16 Dabble legs stand from 85% to 62%. The builders get a swap-player hint, never a tighter rung.
- **Today (as of 09:54 AM PT).** 1,310 NBA and NHL legs, none blocked, 20 legs on two Day-To-Day players (Anthony Davis, Stephen Curry) marked swap-player. No injury or scoreboard snapshot is saved yet for the slate, and the tracker covers no NFL, NCAAF or NCAAB leg.
- **Forward test frozen.** 293 allowed legs at mid 0.90+ carry 271.3 predicted hits; fewer than 256 counts against the mid anchor.
- **Nothing is promoted.** Section 9 gives the gates. The one owner decision that does not need more data is whether the pre-bet audit's started-game BLOCK should bind the placer.

## 1. Scope and what was already known

### 1.1 The literal heading

`research/discovery/2026-12-24_discovery.md` lines 27–31 record that Reddit returned an HTML placeholder, Hacker News returned no hits, the arXiv export API timed out once and throttled once (the abstract page was used instead), and 6 of 8 allowed web fetches were attempted. The brief queue turns every heading of the scout files into a topic (found by CLA-182; not re-read here), which is why a status note became an implementation brief. Section 5.11 covers the literal content with a small source board.

### 1.2 The leg-level reading

A parlay leg rests on several inputs: a quote, a model number, an injury label, a start time. "Source status" at leg level asks whether each was present and current when the leg was chosen. Earlier briefs established:

| Finding | Source |
|---|---|
| Model age, quote age, width and injury label as leg flags never beat the mid on Brier | CLA-182 |
| The tracker writes a row only on a change, so "quote age" is time since the last *change*; the last *look* is known per sport from the run log | CLA-209; `research/forward_tracker/ft_common.py:62` |
| Legs placed after the start with no live label under-hit their ask; the audit's BLOCK did not stop placement | CLA-209; `research/preflight/prebet_audit.py:6`, `:1202` |
| The wide-quote shortfall is an empty book (bid under 30c) | CLA-213 |
| Listed NBA players void often; a leg's last row can carry an old label | CLA-272 |

### 1.3 What is new here

1. Python that runs, with tests, replacing three unexecuted ports (CLA-182, CLA-209, CLA-272).
2. An independent re-implementation check: the Python agrees with CLA-272's jq on every shared field.
3. Two block rules the jq sidecar lacks: the empty book, and the 0–15 minute window after start (aligned with the audit, which blocks at `start <= now`).
4. A split of "no status" into `REQUOTE` (logger gap) and `NO_COVERAGE` (leg outside the tracker), with evidence that neither is a veto.
5. A feed board built from stamps inside files, safe for replay, and a 16-leg slip summary.

## 2. Verified facts and open hypotheses

| Statement | Status |
|---|---|
| The Python reproduces CLA-272's jq status on 32,773 legs | Verified (section 5.1) |
| The mid is calibrated on allowed legs in each band and fold | Verified, Dec 3–26 (5.3) |
| Empty-book legs hit about 50% in every fold | Verified, but the 30c threshold was picked on the full sample by CLA-213 (5.4) |
| Started legs with no live label under-hit the ask | Verified on 229 placed legs; the Dec 25–26 slice is weaker (−2.0, SE 3.0) (5.8) |
| Listed players void at 36% | Verified on 47 player-games; small (5.7) |
| A swap away from a listed player costs nothing in hit rate | Hypothesis; replacement cost not measured |
| How Kalshi pays a combo that holds a void leg | Not verified; not observable on disk (CLA-209) |
| The void rate of game-level legs (spreads, totals) | Not measured |
| Status rules for NFL, NCAAF and MLB legs | Untested; the tracker has never logged them |

## 3. Data and tooling

Python 3 with pytest ran in this session, unlike the earlier source-status briefs. All programs are in `research/claude_architect/reports/CLA-275_scripts/` and were executed; the README lists commands and check values.

| Input | Rows | Used for |
|---|---:|---|
| `CLA-182_scripts/q.jsonl` | 220,855 quotes, 32,773 legs, Dec 3–26 | Tracker rows as they changed (NBA props, NHL points, NCAAB lines) |
| `CLA-182_scripts/legs.jsonl`, `CLA-209_scripts/asof.jsonl` | 32,322 graded legs; 31,492 with a void flag (through Dec 25) | Outcomes |
| `research/forward_tracker/runs.jsonl` | 383 logger runs | Last look per sport |
| `CLA-209_scripts/pj.jsonl` | 4,711 unique placed legs, Dec 1–26 | Status at the recorded placement time |
| `CLA-272_scripts/shadow_hist_t60.jsonl` | 32,773 | Parity reference |
| `research/forward_tracker/log.jsonl` (rows of the Dec 27 slate only) | 1,310 legs | Today's shadow file |

Method. Every status is computed by the production-candidate function `leg_status` at a decision time, from rows stamped at or before that time. Checkpoints are 180, 60 and 10 minutes before the scheduled start, plus the recorded placement time for placed legs. Standard errors are clustered by slate date. Folds are Dec 3–10, 11–17, 18–23 and 25–26. Walk-forward shifts use only earlier slates, with the first five slates as warm-up.

One honest limit on "walk-forward": the thresholds were set by earlier briefs that had seen the same December data. The fold tables show stability, not a clean out-of-sample test. The clean test starts with the file frozen in section 5.10.

## 4. Prototype design

### 4.1 Layers

| Layer | Schema | One row per | Read by |
|---|---|---|---|
| Leg | `cla275.source_status.leg.v1` | candidate leg at one decision time | Parlay builder, Dabble builder, pre-bet audit, post-mortem |
| Ticket | `cla275.source_status.ticket.v1` | Kalshi ticket or Dabble slip | Pre-bet audit |
| Feed | `cla275.source_status.feed.v1` | feed × sport | Operators; informational |
| Scout | `cla275.source_status.scout.v1` | web source × discovery run | Research queue |

### 4.2 Feature definitions

```
sport            alias-mapped (cbb -> ncaab, cfb -> ncaaf) or read from the series prefix;
                 anything outside nba, nfl, nhl, ncaab, ncaaf, mlb returns no row
cls              ticker with 4+ dash segments = player prop: "floor" if YES, "ceil" if NO;
                 else "tot" / "spr" by series name, else "ml"
prot             series name contains PROT;   prot_required = (cls == "floor")
twin_leg         the standard-series ticker a *PROT leg is quoted against
player_key       game code + player code (props only);  unit = player_key, or game code
cur, prev        latest and previous tracker row with logged time <= asof
tip              start time on `cur` (the schedule as known at asof), or supplied by the caller
min_to_tip       (tip - asof) / 60
phase            "pre" if min_to_tip > 0; "tipping" if -15 <= min_to_tip <= 0; "live" below -15;
                 "unknown" without a start time
quote_change_age (asof - cur.t) / 60          minutes since the quote last CHANGED
look_age         (asof - last logger run covering the sport) / 60     minutes since last FETCH
model_age_h      (asof - cur.model_generated) / 3600
width            cur.ask - cur.bid (bid counted as 0 when missing)
p_ref            (ask + bid) / 2 when bid > 0, else the ask
empty_book       (bid missing or bid < 0.30) and width >= 0.08
last_change_kind first | model_only | px_up | px_dn | px_flat
inj_label        label on the player's most recently changed leg row at or before asof
                 (player_labels); falls back to the leg's own row
void_p           frozen table: NBA Not listed 0.0099, Day-To-Day 0.2756, Questionable 0.0785,
                 no label 0.0217; any other listed label takes the Day-To-Day value;
                 NHL 0.013 (base rate, no label source); other sports null
```

The NBA void table is CLA-272's frozen table, reused unchanged so that the two sidecars cannot disagree. The NHL base rate is new (23 voids in 1,773 player-games).

### 4.3 Flags, gates and the evidence for each

| Flag | Rule | Gate | Evidence |
|---|---|---|---|
| `PHASE_STARTED_NO_LIVE_P` | start time reached and no live probability on the leg | **BLOCK** | 229 placed legs: 84.7% vs 89.3c ask (5.8). Same rule as `prebet_audit.py:1202` |
| `EMPTY_BOOK` | bid missing or under 30c, and 8c+ wide | **BLOCK** | 127 legs at ask 80c+: 49.6% vs 95.3c ask, `cal_p` 83.6% (5.4) |
| `NO_TRACKER_QUOTE` | no tracker row at or before asof | NO_COVERAGE | 1,777 placed legs hit 86.2% vs 86.2c ask: not a signal (5.8) |
| `LOOK_STALE_90M` | row exists, no logger run for the sport in 90 min | REQUOTE | 1,188 legs on 4 outage dates; the old mid scored as well as the last one (5.6) |
| `PHASE_UNKNOWN` | no start time | REQUOTE | Phase cannot be checked |
| `VOID_RISK_INJ` | player label other than "Not listed" | ALLOW, hint `swap_player` | 17 of 47 player-games voided (5.7) |
| `NO_MODEL_P` | row has no `cal_p` | ALLOW, status AMBER | Never fired on a graded leg |

Telemetry, logged with no effect on gate, status, hint or audit check:

| Flag | Rule | Result at mid 0.90+ (allowed legs, tip − 60) |
|---|---|---|
| `MODEL_STALE_6H` | model stamp 6 h or older | +0.1 points vs mid (SE 0.5), 3,288 legs |
| `QUOTE_WIDE_5C` | 4.5c or wider with a real bid | +1.3 (SE 1.0), 878 legs |
| `QUOTE_SETTLING` | price drop or first listing inside 35 min | −0.4 (SE 0.9), 598 legs |

`gate` = BLOCK if either block flag; else NO_COVERAGE if there is no row; else REQUOTE on a logger gap or unknown phase; else ALLOW.
`status` = RED (BLOCK), GREY (NO_COVERAGE), AMBER (REQUOTE, listed player, or no model number), GREEN.

### 4.4 What each consumer reads

| Consumer | Field | Values |
|---|---|---|
| Parlay builder | `builder_hint` | `ok`; `swap_player` (pick a different player; `swap_rule` is always `different_player_never_tighter_rung`); `unverified` (use the builder's own live quote); `exclude` |
| Parlay builder | `p_use`, `p_use_basis` | The mid for ALLOW legs (`mid`); null on BLOCK, REQUOTE and NO_COVERAGE. For a YES prop on the standard series the basis is `mid_of_standard_twin`: gate, phase and void fields carry over to the *PROT leg the builder must buy, the probability does not. For a *PROT ticker `p_use` is null with basis `prot_needs_own_ask` (CLA-205 and CLA-210 found protected YES legs at 90–95c hit about 86% whatever the twin mid says) |
| Dabble 16-leg builder | `actions.dabble16`, `void_p`, `slip_summary()` | `KEEP`, `SWAP_PLAYER`, `REFRESH_QUOTE`, `USE_OWN_QUOTE`; the slip is `ready` only with exactly 16 legs, no swap and no unverified leg |
| Pre-bet audit | `audit_check`, `audit_checks` | PASS / UNVERIFIED / FLAG / BLOCK, same words and order as `prebet_audit.py:76`. Five checks: `source_phase`, `source_book`, `source_look`, `source_model`, `source_void_risk` |
| Pre-bet audit | `ticket_verdict()` | `rule_flags`: `YES_PROP_NOT_PROT` (Kalshi), `DABBLE_NOT_16`; worst leg check; `block_legs`; `stake_usd` passed through in dollars |
| Post-mortem | `grade()` | `hit`, `miss_on_allowed_leg`, `miss_on_blocked_leg`, `miss_unverified_leg`, `void_listed_player`, `void_unflagged`, `ungraded` |

Fields shared with `cla272.source_status.v3` (`cls`, `player_key`, `trk_ask`, `trk_bid`, `p_ref`, `void_p`, `inj_label`, `builder_hint`, `audit_check`, `flags`, `telemetry`, `status`) keep the same names and meaning, so a reader written for one file reads the other. On today's slate the two files give the same hint on all 1,310 legs.

### 4.5 Pseudocode

```
labels = player_labels(rows_by_leg, asof)                 # newest label per player
for each candidate leg:
    rows  = tracker rows of std_ticker(leg), logged <= asof
    row   = leg_status(ticker, side, asof, rows, runs[sport],
                       live_p = leg.live_p, tip = leg.start, player_label = labels[player])
    if row.gate == BLOCK:            drop the leg; replace with a different player
    elif row.gate != ALLOW:          re-quote from the builder's own source, then re-run
    elif row.builder_hint == swap_player:   prefer a different unlisted player
    else:                            leg probability = row.p_use (mid), except *PROT YES legs
ticket = ticket_verdict(rows, venue)                     # *PROT rule, exactly 16 on Dabble
after settlement: grade(row, result, void)
```

## 5. Results

### 5.1 Parity with the jq sidecar

`parity_cla272.py` recomputed the status of every leg in CLA-272's history file at the same decision time.

| Check | Result |
|---|---|
| Rows compared | 32,773 |
| Mismatches on phase, change age, look age, model age, ask, bid, mid, change kind, injury label, class, *PROT requirement, player key | 0 |
| Rows where an age differs by one rounding step (jq rounds half up, Python half to even) | 2,605 change age, 2,914 look age, 100 model age; all within 0.1 min or 0.01 h |
| Phase differences before a fix | 50 legs whose start time changed between rows; the Python now reads the start time on the row in force |
| Flag differences by design | 155 legs flagged `EMPTY_BOOK` here and `QUOTE_WIDE_5C` there; 741 quote-less legs carry only `NO_TRACKER_QUOTE` here; 45 are `SPORT_NOT_TRACKED` there |
| Status moved from GREEN or AMBER there to RED here | 157 legs (the empty-book rule) |

The void counts also agree exactly: 17 of 47 listed and 13 of 1,334 unlisted player-games, 36 Day-To-Day with 15 voids, 11 Questionable with 2.

### 5.2 Gate table

Graded legs with a tracker quote at the checkpoint.

| Checkpoint | Gate | Legs | Slates | Hit | Mid | Ask | `cal_p` | Hit − mid (SE) | Brier mid | Brier ask | Brier `cal_p` |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Tip − 180 | ALLOW | 25,521 | 19 | 83.5% | 0.829 | 0.842 | 0.842 | +0.6 (0.3) | 0.1270 | 0.1270 | 0.1312 |
| Tip − 180 | REQUOTE | 2,060 | 14 | 83.5% | 0.825 | 0.863 | 0.854 | +1.1 (1.0) | 0.1230 | 0.1242 | 0.1343 |
| Tip − 180 | BLOCK | 142 | 16 | 45.8% | 0.511 | 0.900 | 0.816 | −5.3 (5.6) | 0.2356 | 0.4303 | 0.3595 |
| Tip − 60 | ALLOW | 29,716 | 20 | 83.6% | 0.830 | 0.842 | 0.842 | +0.6 (0.2) | 0.1264 | 0.1264 | 0.1306 |
| Tip − 60 | REQUOTE | 1,188 | 4 | 83.5% | 0.826 | 0.863 | 0.856 | +0.9 (1.4) | 0.1233 | 0.1234 | 0.1326 |
| Tip − 60 | BLOCK | 156 | 18 | 46.2% | 0.505 | 0.897 | 0.820 | −4.3 (5.9) | 0.2374 | 0.4431 | 0.3610 |
| Tip − 10 | ALLOW | 30,972 | 20 | 83.5% | 0.830 | 0.842 | 0.843 | +0.5 (0.2) | 0.1266 | 0.1266 | 0.1308 |
| Tip − 10 | REQUOTE | 1,155 | 7 | 83.7% | 0.823 | 0.857 | 0.857 | +1.4 (1.2) | 0.1229 | 0.1225 | 0.1314 |
| Tip − 10 | BLOCK | 195 | 18 | 48.7% | 0.536 | 0.906 | 0.831 | −4.8 (4.9) | 0.2158 | 0.4140 | 0.3490 |

Blocked legs are calibrated at their mid (about 50c) and badly wrong at their ask and at `cal_p`. A builder that ranks by the mid never selects them; a builder that reads the ask or `cal_p` would.

Restricted to asks of 80c and above at tip − 60: ALLOW 20,615 legs hit 89.2% (mid 0.888, ask 0.901); REQUOTE 893 legs hit 89.8% (mid 0.887); BLOCK 127 legs hit 49.6% (ask 0.953).

### 5.3 Calibration of `p_use` on allowed legs (tip − 60)

| Scope | Mid band | Legs | Hit | Mid | Ask | Hit − mid (SE) | Brier mid | Brier ask | Brier `cal_p` |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| All | 0.80–0.90 | 10,052 | 85.6% | 0.853 | 0.864 | +0.3 (0.4) | 0.1226 | 0.1226 | 0.1247 |
| All | 0.90–0.95 | 6,131 | 92.4% | 0.922 | 0.935 | +0.2 (0.3) | 0.0704 | 0.0706 | 0.0726 |
| All | 0.95+ | 3,383 | 97.0% | 0.965 | 0.978 | +0.5 (0.4) | 0.0287 | 0.0287 | 0.0317 |
| NBA | 0.90–0.95 | 2,576 | 92.6% | 0.922 | 0.930 | +0.4 (0.6) | 0.0689 | 0.0689 | 0.0689 |
| NBA | 0.95+ | 860 | 95.7% | 0.961 | 0.971 | −0.4 (0.7) | 0.0412 | 0.0414 | 0.0413 |
| NHL | 0.90–0.95 | 493 | 92.7% | 0.920 | 0.929 | +0.7 (1.4) | 0.0682 | 0.0681 | 0.0681 |
| NCAAB | 0.90–0.95 | 3,062 | 92.2% | 0.922 | 0.939 | −0.1 (0.5) | 0.0721 | 0.0724 | 0.0764 |
| NCAAB | 0.95+ | 2,491 | 97.5% | 0.966 | 0.980 | +0.8 (0.5) | 0.0247 | 0.0247 | 0.0288 |

By leg class at mid 0.90+:

| Class | Legs | Slates | Hit | Mid | Ask | Hit − mid (SE) |
|---|---:|---:|---:|---:|---:|---:|
| YES prop floor (standard series) | 863 | 18 | 92.2% | 0.925 | 0.933 | −0.3 (0.7) |
| NO prop ceiling | 3,098 | 19 | 93.6% | 0.932 | 0.941 | +0.4 (0.5) |
| NCAAB spread | 3,101 | 18 | 95.7% | 0.951 | 0.965 | +0.5 (0.5) |
| NCAAB total | 2,318 | 18 | 92.9% | 0.929 | 0.947 | −0.0 (0.6) |
| NCAAB moneyline | 134 | 16 | 97.8% | 0.962 | 0.967 | +1.6 (1.1) |

By fold at mid 0.90+:

| Fold | Legs | Hit | Mid | Hit − mid (SE) | Brier mid | Brier ask | Brier `cal_p` |
|---|---:|---:|---:|---:|---:|---:|---:|
| Dec 3–10 | 3,651 | 93.6% | 0.936 | −0.0 (0.4) | 0.0598 | 0.0601 | 0.0622 |
| Dec 11–17 | 2,719 | 94.4% | 0.939 | +0.6 (0.3) | 0.0520 | 0.0521 | 0.0548 |
| Dec 18–23 | 2,655 | 94.2% | 0.939 | +0.3 (0.3) | 0.0544 | 0.0545 | 0.0570 |
| Dec 25–26 (NBA only) | 489 | 94.7% | 0.931 | +1.6 (0.5) | 0.0503 | 0.0501 | 0.0502 |

The mid is the best single number on disk for an allowed leg. The ask overstates by about one point throughout.

### 5.4 The empty book

Legs asked at 80c or more whose bid is missing or under 30c with the quote 8c+ wide.

| Checkpoint | Fold | Legs | Hit | Ask | Mid | `cal_p` |
|---|---|---:|---:|---:|---:|---:|
| Tip − 60 | Dec 3–10 | 92 | 48.9% | 0.957 | 0.541 | 0.833 |
| Tip − 60 | Dec 11–17 | 25 | 52.0% | 0.950 | 0.504 | 0.830 |
| Tip − 60 | Dec 18–23 | 7 | 57.1% | 0.930 | 0.496 | 0.896 |
| Tip − 60 | Dec 25–26 | 3 | 33.3% | 0.927 | 0.493 | 0.837 |
| Tip − 60 | All | 127 | 49.6% | 0.953 | 0.530 | 0.836 |
| Tip − 180 | All | 114 | 51.8% | 0.960 | 0.538 | 0.832 |
| Tip − 10 | All | 155 | 49.0% | 0.942 | 0.523 | 0.839 |

- The hit rate sits near 50% in every fold and at every checkpoint, 45 points under the ask and 33 under `cal_p`.
- The case is getting rare: 92 legs in the first week, 3 in the last two slates.
- 125 of the 127 had a bid of 1–29c; the two with no bid at all were 99c asks that hit.
- Wide quotes with a real bid are fine: 2,527 legs with a 4.5c+ width hit 90.2% against a 0.885 mid.
- A middle group exists: 75 legs with a bid of 30–59c hit 80.0% against a 0.916 ask and a 0.692 mid. They are left to `p_use` (the mid ranks them out of any 90% slot); the 30c threshold was not moved after seeing this.
- None of the 4,711 placed legs was an empty-book leg at placement. The rule is a guard for any builder path that takes probability from the ask or from `cal_p`.

### 5.5 Telemetry flags: walk-forward against the mid

Allowed legs at mid 0.90+ at tip − 60 (9,514 legs; 7,236 test legs after five warm-up slates). Shift for a cell = sum of (hit − mid) over earlier slates ÷ (n + 200). Baseline Brier of the mid on the test legs: 0.05399.

| Cell key | Flagged legs | Flagged hit − mid (SE) | Δ Brier all | NBA | NHL | NCAAB |
|---|---:|---:|---:|---:|---:|---:|
| Sport × `MODEL_STALE_6H` | 3,288 | +0.1 (0.5) | +0.00010 | +0.00016 | +0.00017 | +0.00005 |
| Sport × `QUOTE_WIDE_5C` | 878 | +1.3 (1.0) | +0.00004 | +0.00003 | +0.00016 | +0.00004 |
| Sport × `QUOTE_SETTLING` | 598 | −0.4 (0.9) | +0.00002 | +0.00006 | +0.00017 | −0.00001 |
| Sport × any flag | — | — | +0.00006 | | | |
| Sport only | — | — | +0.00003 | | | |
| Sport × class | — | — | +0.00004 | | | |

Positive means worse than the raw mid. Eleven of the twelve flag cells are worse; the one gain is 0.00001. `NO_MODEL_P` never fired on a graded leg. This repeats CLA-182, CLA-209 and CLA-272 with independently written code.

### 5.6 Logger gaps (REQUOTE)

At tip − 60, 1,188 graded legs had no logger run for their sport in the previous 90 minutes: 218 on Dec 14, 5 on Dec 15, 80 on Dec 18 and 885 on Dec 19; 1,170 NCAAB, 18 NHL, none NBA.

| Group | Legs | Brier of the mid in force | Brier of the last pre-game mid | Mean move | Moved 5c+ |
|---|---:|---:|---:|---:|---:|
| REQUOTE | 1,188 | 0.1233 | 0.1237 | 0.4c | 1.3% |
| ALLOW | 29,716 | 0.1264 | 0.1262 | 0.6c | 0.8% |

The stale mid lost nothing. `REQUOTE` is a procedural state: the sidecar cannot vouch for the quote, so the builder must use its own. It is not a hit-rate filter and must not be scored as one.

### 5.7 Voids and the injury label

Player-games with at least one tracked leg at tip − 60; void = the leg's market settled without a yes or no. Results run through Dec 25.

| Sport | Label at tip − 60 | Player-games | Voids | Rate |
|---|---|---:|---:|---:|
| NBA | Not listed | 1,334 | 13 | 1.0% |
| NBA | Day-To-Day | 36 | 15 | 41.7% |
| NBA | Questionable | 11 | 2 | 18.2% |
| NHL | (no label source) | 1,773 | 23 | 1.3% |

- By fold the listed void counts are 5 of 12, 4 of 13, 7 of 17 and 1 of 5.
- Reading the label from each leg's own last row gives 57 "listed" player-games with the same 17 voids. The player-level roll-up removes 10 stale listings and loses no void.
- Walk-forward (label rate from earlier slates only, prior weight 20 at 2%): on 1,134 test player-games the label prior scores Brier 0.01823 against 0.02074 for a single base rate. It under-predicts listed players (22.2% predicted, 30.0% realised, n 40) and is close for unlisted (0.97% against 1.10%, n 1,094).
- Listed players who play are not worse legs: 70 settled legs at mid 0.90+ hit 97.1% against a 0.926 mid. The label carries void risk only, so `p_use` is not cut.

Effect on a 16-leg slip, using the frozen table: 16 unlisted NBA players all stand with probability 0.9901^16 = 85.3%. Replace one with a Day-To-Day player and it is 62.4%; with a Questionable player, 79.4%. Even a clean slip loses a leg to a void about one time in seven.

### 5.8 Placed legs at the recorded placement time

4,711 unique placed legs (earliest placement per ticker, side and slate; NBA, NHL, NCAAB; Dec 1–26). A leg counts as live-labelled when its ticket tag or ledger note says so.

| Gate at placement | Legs | Slates | Hit | Ask | Hit − ask (SE) |
|---|---:|---:|---:|---:|---:|
| ALLOW | 2,705 | 14 | 86.5% | 0.872 | −0.7 (0.7) |
| NO_COVERAGE (leg not in the tracker) | 1,777 | 15 | 86.2% | 0.862 | −0.0 (0.5) |
| REQUOTE | 0 | — | — | — | — |
| BLOCK (started, no live label) | 229 | 8 | 84.7% | 0.893 | −4.5 (1.8) |
| Live-labelled after start | 13 | 1 | 100% | 0.909 | — |

BLOCK by slice:

| Slice | Legs | Hit | Ask | Hit − ask (SE) |
|---|---:|---:|---:|---:|
| Dec 11–17 | 9 | 77.8% | 0.856 | −7.8 (2.4) |
| Dec 18–23 | 152 | 84.9% | 0.904 | −5.5 (2.0) |
| Dec 25–26 | 68 | 85.3% | 0.873 | −2.0 (3.0) |
| 0–15 min after start | 52 (one slate) | 84.6% | 0.911 | −6.5 |
| More than 15 min after start | 177 | 84.8% | 0.887 | −4.0 (2.2) |

- Allowed legs sit 0.7 points under their ask in every fold (−0.7, −0.5, −0.7, −0.8), which is the ordinary ask-to-mid gap.
- Blocked legs sit 3.9 points lower than allowed legs (z about −2.0). The latest two slates show the same sign at half the size.
- The 0–15 minute window comes from one slate. It is blocked to match the audit's rule, not on its own evidence.
- The 1,777 legs outside tracker coverage (NBA 1,204, NHL 420, NCAAB 153: first-half lines, game totals and similar) hit exactly their ask. Missing coverage is not a warning sign.
- In dollars, CLA-272 counted 45 tickets and $140.92 staked that held such a leg, none of which won, and CLA-209 found four tickets ($19.98) placed seconds after a BLOCK receipt. Those figures were not recomputed here.

### 5.9 A 16-leg proxy slip per slate

One slip per slate from the tracker's Kalshi legs (NBA, NHL, NCAAB) at tip − 60: the top 16 by the rank key, one leg per player-game or game. This is a proxy for selection logic only; Dabble board legs and prices are not on disk for these dates.

| Rank key | Gate applied | Slates | Mean hits of 16 | Perfect slips | 15+ hits | Blocked legs picked | Sum of mid | Sum of ask |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| Ask | no | 20 | 15.55 | 13 | 19 | 8 | 15.34 | 15.82 |
| Ask | yes | 20 | 15.65 | 13 | 20 | 0 | 15.51 | 15.82 |
| Mid | no | 20 | 15.60 | 14 | 18 | 1 | 15.65 | 15.79 |
| Mid | yes | 20 | 15.60 | 14 | 18 | 0 | 15.65 | 15.79 |

- Ranked by the mid, the gate changes nothing: the mid already ranks empty books out. Predicted hits (15.65) match realised (15.60).
- Ranked by the ask, the gate removed 8 blocked legs and lifted the worst slate from 13 to 15 hits, a net of 2 hits in 320 legs. That is within noise.
- Only 1 of 304 top-16 legs voided, with or without the gate, because the top of the list is dominated by NCAAB game lines.

### 5.10 Today's slate and the feed board

Frozen at 17:53:55 UTC (09:53:55 AM PT) on Dec 27, two hours before the first start (20:00 UTC).

| Item | Value |
|---|---|
| Legs | 1,310 (NBA 1,201, NHL 109) |
| Gate | ALLOW 1,310 |
| Hint | `ok` 1,290; `swap_player` 20 (Anthony Davis 8 legs, Stephen Curry 12 legs; both Day-To-Day, `void_p` 0.2756) |
| Telemetry | `MODEL_STALE_6H` on all 1,310 (forecast stamped 00:01 AM PT); `QUOTE_WIDE_5C` on 16 |
| Agreement with CLA-272's file (as of 09:22 AM PT) | 1,290 ok/ok, 20 swap/swap |

Feed board at the same time:

| Feed | NBA | NHL | NFL | NCAAB | NCAAF | MLB |
|---|---|---|---|---|---|---|
| Tracker logger (90 min) | PASS, 48 min | PASS, 48 min | never logged | last run Dec 23 | never logged | never logged |
| Model forecast file (6 h) | 9.9 h old | 9.9 h old | 9.8 h old (`nfl_2026-12-27_v4.json`) | none | none | none |
| Injury snapshot (90 min) | none saved | none saved | none saved | none | none | none |
| Scoreboard snapshot (30 min) | none saved | none saved | none saved | none | none | none |

- `research/availability/snapshots/2026-12-27/` did not exist at the as-of time. An audit run now would return UNVERIFIED for injury freshness (`prebet_audit.py:1172`) and could not check game state from a scoreboard.
- The board is operator telemetry. It changes no leg gate; section 5.5 shows forecast age has no leg-level content.
- NFL has games and a forecast file today but no tracker rows, so every NFL leg is `NO_COVERAGE` and only the phase check applies, with a start time supplied by the caller.

Forward test (file `forward_test_2026-12-27.json`): 293 legs with hint `ok` and `p_use` of 0.90 or more, on 138 player units (200 NO ceilings, 93 YES floors on the standard series; NBA 269, NHL 24). Predicted hits 271.32 (92.6%). Standard deviation 4.5 if legs were independent, 7.5 if a player's legs move together. **Fewer than 256 hits counts against the mid anchor.** The 20 swap-player legs are the void test: two player-games, so only a tally, not a test.

### 5.11 The literal heading: scout source board

Parsed from the three `*_prefetch.json` files and the "Source status" sections of the three scout notes (Dec 17, 24, 26); 46 rows in `scout_source_status.jsonl`.

| Source | Runs | Runs with usable content | Attempts | Usable | Advice |
|---|---:|---:|---:|---:|---|
| Reddit (10 seed subreddits) | 3 | 0 | 33 | 0 | Stop spending fetch allowance |
| arXiv | 3 | 3 | 5 | 4 | Keep; use abstract pages when the export API fails |
| Hacker News | 3 | 3 | 4 | 3 | Keep; the Dec 24 search returned nothing |
| GitHub | 3 | 3 | 3 | 3 | Keep |
| Web search | 1 | 0 | 1 | 0 | One throttled call on Dec 26 |

This board has no bearing on any leg. Its use is to stop the scout from burning two of its eight fetches per run on a source that has not answered once.

## 6. What this means for each target

| Target | Reading |
|---|---|
| Protected star floors | Status fields (phase, book, void risk) come from the standard twin and carry over to the *PROT leg. The probability does not: `p_use` is null for a *PROT ticker and marked `mid_of_standard_twin` on the twin. A listed star gets `swap_player`; the rule text forbids a tighter rung |
| Right-tail breakouts / NO ceilings | Calibrated at the mid: 3,098 ceiling legs at 0.90+ hit 93.6% against 0.932. The empty-book guard matters most here, because thin high rungs are where a 95c ask sits on a 20c bid |
| Tail-total and spread boosters | NCAAB spreads at 0.90+ hit 95.7% against 0.951 and totals 92.9% against 0.929 on tracked dates. NFL, NCAAF and NHL game lines are outside the tracker: `NO_COVERAGE`, phase check only |
| Dabble 16-leg accuracy | The slip is ready only at exactly 16 legs with no swap and no unverified leg. Void risk is the status input that matters: one Day-To-Day player takes the all-stand chance from 85% to 62% |
| Combo multiplier efficiency | Use `p_use` (mid) as the leg probability in the fair multiplier. Pricing a blocked leg at its ask would have overstated its chance by 45 points |
| Pre-bet audit | Five `source_*` checks per leg in the audit's own vocabulary; `ticket_verdict` repeats the *PROT and 16-leg rules as a second line of defence |
| Post-mortem | `grade()` separates a miss on a blocked leg (a process fault) from a miss on an allowed leg (variance at a calibrated price) and a void on a listed player (a foreseeable void) |

## 7. Shadow-output schemas

### 7.1 `cla275.source_status.leg.v1`

| Field | Type | Meaning |
|---|---|---|
| `schema`, `asof_utc`, `slate`, `sport` | string | Slate is the Pacific date of the start |
| `leg`, `ticker`, `side`, `cls`, `prot`, `prot_required`, `twin_leg`, `player_key`, `unit`, `ticket_tag` | string / bool | Identity and class; `unit` is the exposure unit |
| `tip_utc`, `min_to_tip`, `phase` | string / number | `pre`, `tipping`, `live`, `unknown` |
| `quote_changed_utc`, `quote_change_age_min`, `last_change_kind` | string / number | Last change of the quote |
| `last_look_utc`, `look_age_min` | string / number | Last logger run covering the sport |
| `model_generated_utc`, `model_age_h` | string / number | Model stamp on the row in force |
| `trk_ask`, `trk_bid`, `width`, `p_ref`, `p_model`, `p_live` | number / null | Quote, mid, production `cal_p`, live probability |
| `inj_label`, `inj_label_src`, `inj_label_age_min` | string / number | `player_rollup` or `leg_row` |
| `void_risk`, `void_p`, `void_p_basis` | string / number | `low` or `elevated`; table value and where it came from |
| `flags`, `telemetry` | list | Section 4.3 |
| `gate`, `status` | string | ALLOW / REQUOTE / NO_COVERAGE / BLOCK; GREEN / AMBER / GREY / RED |
| `p_use`, `p_use_basis` | number / string | `mid`, `mid_of_standard_twin`, `live_p`, `prot_needs_own_ask`, `none` |
| `builder_hint`, `actions.kalshi_parlay`, `actions.dabble16`, `swap_rule` | string | Section 4.4 |
| `audit_check`, `audit_checks` | string / object | Worst of the five checks, and each check |
| `action`, `stake_usd` | string / number | Always `none` and 0.0 |
| `void`, `result`, `postmortem` | filled by `grade()` | 1 hit, 0 miss |
| `player`, `team`, `market`, `threshold`, `game_id` | from the tracker row | Join keys for the Dabble board |

### 7.2 `cla275.source_status.ticket.v1`

`venue`, `ticket`, `n_legs`, `stake_usd` (dollars), `rule_flags`, `audit_check`, `n_block`, `n_unverified`, `n_swap_player`, `block_legs`, `action` (always `none`); for Dabble a `slip` object: `exactly_16`, `swap_player`, `unverified`, `dup_units`, `p_all_legs_stand`, `expected_hits_on_scored`, `n_scored`, `ready`.

### 7.3 `cla275.source_status.feed.v1`

`asof_utc`, `slate`, `feed` (`tracker_logger`, `model_forecast`, `injury_snapshot`, `scoreboard_snapshot`), `sport`, `stamp_utc`, `age_min`, `limit_min`, `status`, `source`; plus a `rollup` of the worst status per sport.

### 7.4 `cla275.source_status.scout.v1`

`run_date`, `layer` (`prefetch` or `scout_note`), `source`, `family`, `raw_status`, `state` (`ok`, `blocked`, `throttled`, `timeout`, `skipped`, `placeholder`, `empty`, `error`), `usable`.

## 8. Unit tests

`test_source_status.py`: 22 tests, all passing (`22 passed in 0.3 s`). Examples, NBA rebounds NO leg, start 7:00 PM PT, decision 5:45 PM PT unless stated:

| Case | Input | Expected |
|---|---|---|
| Unchanged but watched | last change 4:00 PM, logger run 5:30 PM, 0.92 / 0.90 | ALLOW, GREEN, change age 105, look age 15, `p_use` 0.91 |
| Telemetry only | price drop 10 min ago, 5c wide, model 9 h old | three telemetry flags; gate, status, hint and audit check unchanged |
| Logger gap | only run at 4:00 PM | REQUOTE, `p_use` null, `source_look` FLAG |
| Started | decision 7:00, 7:05 or 7:40 PM, no live probability | BLOCK, RED, `exclude`, Dabble `SWAP_PLAYER`; 6:59 PM is still `pre` |
| Started with live probability 0.97 | decision 7:40 PM | ALLOW, `p_use` 0.97, basis `live_p` |
| Future rows | a row logged 6:30 PM with a new price and label | ignored |
| Empty book | bid missing, 0, 5c or 29c under a 93c ask | BLOCK, `source_book` BLOCK, swap rule text present |
| Wide with real bid | 0.93 / 0.85 | ALLOW, `p_use` 0.89 |
| Listed player | label Day-To-Day | ALLOW, AMBER, `swap_player`, `void_p` 0.2756, `p_use` unchanged |
| Label roll-up | leg A unlisted at 3:30 PM, leg B Day-To-Day at 5:20 PM | leg A is `elevated` with source `player_rollup` |
| *PROT leg | protected YES ticker | twin ticker found, `p_use` null, basis `prot_needs_own_ask` |
| Scope | soccer, tennis, UFC | no row; NFL, NCAAF, MLB prefixes map to their sport |
| No coverage | NFL leg with no rows | NO_COVERAGE, GREY, UNVERIFIED; BLOCK once a start time shows the game is live |
| Dabble slip | 16 clean legs / 15 / 17 / one Questionable | ready / `DABBLE_NOT_16` BLOCK / BLOCK / not ready, all-stand 0.794 |
| Kalshi ticket | YES prop on the standard series | `YES_PROP_NOT_PROT`, BLOCK |
| Feed board | forecast and injury files stamped after the decision time | not used |
| Scout parser | sample prefetch and note | Reddit `stop_spending_fetch_budget`, arXiv `keep` |

## 9. Promotion criteria

Nothing is promoted by this report. Gates apply to legs settled after 2026-12-27.

**Sidecar as a read-only shadow feed.** All of: the 22 tests pass in the owner's environment; seven consecutive slates each produce one leg file and one feed file with no schema errors; the parity script stays at zero field mismatches against the jq sidecar on those slates; builders and audit only read the files.

**`PHASE_STARTED_NO_LIVE_P` as a binding block.** No statistical gate: it marks a pre-game number used in play. The owner decision is whether an audit BLOCK binds the placer. Acceptance: on a replay of a slate's receipts, no placement follows a BLOCK without a logged override. Retire the 0–15 minute part if 100 new such legs hit within 2 points of their ask.

**`EMPTY_BOOK` as a builder exclusion.** Adopt as a data-validity guard wherever a leg probability can come from the ask or `cal_p`. Keep it if, on the next 40 empty-book legs at asks of 80c+ from at least 10 new slates, the hit rate is 15 points or more under the ask (date-clustered z ≤ −3). Retire it if those 40 legs hit within 5 points of the ask. Do not widen the 30c threshold without 150 new legs in the 30–59c bid band.

**`swap_player` on listed players.** Use CLA-272's gate unchanged: at least 40 new listed player-games on 15 new slates; listed void rate 15% or more with a Wilson lower bound of 10% and ten times the unlisted rate; the walk-forward label table beats the base rate at player-game level (z ≤ −2.0); 10% or more in each chronological third; replacement legs no more than 1.0 point lower in mid on average. Promote for Dabble first, where a void is known to re-tier the slip.

**`p_use` = mid as the builders' leg probability.** Keep while allowed legs at 0.90+ stay within 1.0 point of the mid on a rolling 2,000 legs and the mid's Brier is no worse than the ask's. Today's test: 256 or more hits of 293.

**`REQUOTE`, `NO_COVERAGE` and the telemetry flags.** Not candidates. They stay as logging. CLA-182's bar stands for reopening any of them: 30 slates, 1,500 flagged legs at 0.90+, a 1.5-point shortfall at z ≤ −2.5 and a walk-forward Brier gain.

**Stop rules.** Drop the sidecar's gate from any consumer if allowed legs at 0.90+ fall 2 points under the mid over 1,000 new legs, or if the parity check breaks and the cause is not found within one slate.

## 10. Proposed tickets for the owners (no code was changed)

| ID | Proposal | Evidence | Acceptance test |
|---|---|---|---|
| T1 | Make the audit's started-game BLOCK binding unless the leg carries a live probability (carried from CLA-209 and CLA-272) | 229 placed legs, −4.5 points against the ask | No placement after a BLOCK without an override record |
| T2 | Builders read `p_use` and `builder_hint`; any path that prices a leg from the ask or `cal_p` applies the empty-book exclusion | 127 legs at 49.6% against a 95.3c ask and 83.6% `cal_p` | Shadow tickets hold no `exclude` leg |
| T3 | Save the slate's injury and scoreboard snapshots before the first build of the day | No Dec 27 snapshot folder at 09:54 AM PT | Feed board shows PASS for NBA and NHL before the first ticket |
| T4 | Put the injury label in the tracker's change test or write a per-run player label file (carried from CLA-272) | 10 stale listings at tip − 60 | A label change with no price change produces a row |
| T5 | Per-leg last-seen stamp in the tracker (carried from CLA-209) | Look age is known per sport only | Latest fetch time recoverable per leg |
| T6 | Tracker or sidecar coverage for NFL and NCAAF ladders and NHL game lines | 1,777 placed legs and every NFL leg today are `NO_COVERAGE` | NFL rows appear in the leg file |
| T7 | Grade Dec 26 onward with voids | Void tests end Dec 25 | Void rows exist for Dec 26 |
| T8 | Drop the Reddit seeds from the scout or replace the feed | 0 usable in 33 attempts over three runs | A run with a Reddit item, or a shorter source list |

## 11. Limits and what was not verified

- Thresholds were chosen by earlier briefs on the same December data. Fold stability is shown; a clean out-of-sample result needs the Dec 27 file graded.
- The replay sets each checkpoint from the leg's final start time; 50 legs changed start time, so their checkpoint is off by the size of the change.
- Look age is per sport. A leg dropped from the logger's candidate list while its sport kept running would look current.
- Placed-leg counts use the earliest placement per unique leg, then filter. CLA-209 showed the other order gives different counts for Dec 25–26.
- The live label comes from ticket tags and ledger notes, not from a recorded live probability.
- The 16-leg proxy uses Kalshi legs. It says nothing about Dabble prices or the Dabble board.
- Void outcomes end Dec 25, cover 47 listed player-games, and exist for NBA props and NHL points only.
- The payout of a Kalshi combo holding a void leg, and the behaviour of Protected Picks on a void, were not verified.
- `research/claude_architect/auto_replenish.py` and `research/live_snipe/preplacement_gate.py` were not re-read; statements about them rest on CLA-182 and CLA-213.
- Line numbers for `ft_common.py` and `prebet_audit.py` were read at 09:55 AM PT on Dec 27; other agents edit these files.
- No NFL, NCAAF or MLB leg has ever been scored by this logic.

## 12. Files

All under `research/claude_architect/reports/CLA-275_scripts/`:

| File | Content |
|---|---|
| `source_status.py` | Prototype module and CLI |
| `test_source_status.py` | 22 unit tests |
| `backtest_source_status.py`, `res_backtest.json` | Walk-forward replay and every table of section 5 |
| `parity_cla272.py`, `res_parity_cla272.json` | Parity with the jq sidecar |
| `forward_register.py`, `forward_test_2026-12-27.json` | Frozen forward test |
| `shadow_leg_status_2026-12-27.jsonl` | 1,310 leg rows |
| `shadow_feed_status_2026-12-27.json` | 24 feed rows and the per-sport roll-up |
| `scout_source_status.jsonl` | 46 scout rows |
| `show_results.py`, `README.md` | Result printer; commands, check values, traps |
