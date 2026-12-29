# CLA-272 — Implementation Prototype: Source status

Worker 3, 2026-12-27 (run 09:10–10:00 AM PT). Research and prototype only. No bets, no RFQs, no production code changed, no database opened.

## 1. Verdict

"Source status" is a section heading in the Dec 26 discovery scout note, not a hypothesis. It lists which web sources the scout could reach. Two earlier briefs (CLA-182, CLA-209) tested the nearest leg-level reading: does the health of a leg's inputs (quote age, model age, quote width, game phase, injury label) say anything about whether the leg hits? This brief turns that work into a prototype that runs end to end on files on disk and writes shadow rows for the parlay builder, the Dabble 16-leg builder and the pre-bet audit.

What the executed prototype shows, on 32,773 tracker legs scored one hour before tip (Dec 3–26) and 11,130 placed ticket-legs (Dec 1–26):

1. **Input-health flags do not move hit rate.** At a mid of 0.90 or more, GREEN legs hit 94.0% against a 93.7% mid (n 9,446) and AMBER legs 93.2% against 93.6% (n 512). In a chronological walk-forward, none of eight status or flag cell shifts beat the raw mid on Brier score (raw mid 0.05483 on 7,678 test legs; every alternative is 0.00002 to 0.00009 worse). This repeats the CLA-182 and CLA-209 nulls with the prototype's own output.
2. **One input predicts something else: voids.** An NBA player carrying a Day-To-Day or Questionable label one hour before tip had his legs voided in 17 of 47 player-games (36%), against 13 of 1,334 (1.0%) for unlisted players. The gap holds in each chronological third (42%, 41%, 28% against 0.9%, 1.2%, 0.8%). A walk-forward void-probability table beats the base rate on Brier score at the player-game level (0.01814 against 0.02074, date-clustered z = −2.8). When a listed player does play, his legs hit at or above the mid (83.2% against 81.7%, n 315).
3. **The label needs a player-level roll-up.** The tracker writes a new row only when a price or model number changes, so a leg's latest row can carry an out-of-date label. Taking the label from the player's most recently changed leg cleared 36 legs wrongly shown as Day-To-Day (0 voided) and caught 13 legs wrongly shown as unlisted (7 voided).
4. **Legs bought after tip with no live probability run under their price.** 466 unique such legs hit 86.7%; on the 294 with a recorded ask the shortfall is 3.5 points (SE 2.0). 45 tickets ($140.92 staked) held at least one; none won. This is a wrong-input check, not a statistical edge, and it stays the only RED status.

What ships with this report (all under `reports/CLA-272_scripts/`):

- Staged jq programs that ran on real data, a Python port with a unittest file that checks the port against the jq outputs, and fixtures. Python is refused in this runner, so **the jq stages produced every number here and the Python port has not been executed**.
- Shadow files: 1,310 candidate legs for today's slate (as of 09:22 AM PT, before first tip), a 222-player board, a six-sport source board, 11,130 placed ticket-leg rows and 294 ticket rows.
- Shadow schemas (section 7), unit-test cases (section 8) and promotion criteria (section 9).

Recommended use, all shadow: the builders read `builder_hint` (`swap_player` for a listed player, in line with the standing rule to switch player rather than tighten the rung), score with `p_use` (the tracker mid), and the pre-bet audit reads `audit_check`. No flag is proposed as a hit-rate veto.

## 2. Scope and what was already known

### 2.1 The literal heading

The scout's "Source status" block says Reddit feeds returned placeholders, web search was refused for the run, and arXiv search was reachable. The three prefetch files on disk agree (section 5.9): Reddit has failed on all three weekly runs. This has no bearing on any leg. It is covered in one table and one proposed ticket.

### 2.2 The leg-level reading

| Brief | What it found |
|---|---|
| CLA-182 | Old model stamp (6 h+), old quote (90 min+), wide quote (5c+): no walk-forward gain over the mid in 13 of 13 flag-by-sport rows. NBA legs with a listed label void 39% of the time |
| CLA-209 | "Quote age" was time since the quote last changed, not since it was last fetched. The placed-leg freshness effect ended by Dec 18. Legs bought after tip with no live label repeated on Dec 25–26. A Python sidecar (`cla209_source_status_v2.py`) was written but never run; its first shadow file covered 493 placed legs only |

### 2.3 What this brief adds

- A pipeline that runs from raw tracker rows to shadow rows, for **candidate legs before placement** (what the builders need) as well as placed ticket-legs (what the audit and post-mortem need).
- Status split into flags that change the status and telemetry that does not, because the telemetry flags are measured nulls.
- A player-level injury label, a void probability per leg, and a ticket roll-up with the probability that no leg voids.
- A sport board and a player board for the slate.
- Per-ticket-leg evaluation (CLA-209 used one row per unique leg and noted that this understates in-play exposure).
- Fixtures with expected outputs, and a Python port tested against them.

## 3. Data, tooling and what ran

| Input | Rows | Use |
|---|---:|---|
| `research/forward_tracker/log.jsonl` (via `CLA-182_scripts/q.jsonl`, 220,855 quotes; today's rows read directly) | 220,855 + 3,337 | Quotes, model stamps, injury labels |
| `research/forward_tracker/runs.jsonl` | 383 | Logger runs: when each sport was last looked at |
| `CLA-182_scripts/legs.jsonl` | 32,773 | Results, including voids (`scalar`), Dec 3–25 |
| `CLA-185_scripts/panel26.jsonl` | 1,265 | Dec 26 hit or miss (voids for Dec 26 are not on disk) |
| `CLA-185_scripts/placed.jsonl` | 18,117 (11,130 from Dec 1) | Placed ticket-legs with placement time, ask, stake, result |
| `research/discovery/*_prefetch.json` | 3 | Scout source statuses |

Sports present in the leg data: NBA, NCAAB and NHL in the tracker; those plus NFL and NCAAF among placed tickets. No MLB (off-season). Nothing outside the six core sports is read; the status stage drops any other sport.

Tooling. `python3 -c` was refused at the start of the run. DuckDB and `jq -f` have been refused in every earlier run of this worker and were not retried. All computation is inline single-line `jq`. Each stage program is saved as a `.jq` file beside the report; the Python port mirrors them. A forked worker saved the stage files, built the fixtures by running the stages, and wrote the port and tests.

Scoring rules used throughout:

- The prediction time for the history panel is tip minus 60 minutes. Only tracker rows and logger runs at or before that time are used. For placed legs the prediction time is the placement time.
- The reference probability is the tracker mid, `(ask + bid) / 2`, or the ask when there is no bid.
- Standard errors are clustered by slate date.
- Walk-forward: dates in order; the first five dates only train; each later date is predicted from strictly earlier dates.

## 4. Prototype design

### 4.1 Stages

| Stage | File | Input → output |
|---|---|---|
| A | `stage_a_normalise.jq` | Tracker log row → slim quote row (epoch times, ask, bid, `cal_p`, model stamp, injury label, player, team) |
| A1 | `stage_a1_asof_inputs.jq` | Logger runs + quote rows + an as-of time → one status-input row per leg: latest and previous row at or before as-of, latest logger run covering the sport |
| A2 | `stage_a2_player_label.jq` | Status-input rows → same rows plus `pinj`: the label on the player's most recently changed leg |
| B | `stage_b_status.jq` | One status-input row → one shadow leg row (pure function of the row) |
| C | `stage_c_sport_board.jq`, `stage_c_player_board.jq` | Shadow leg rows → one row per core sport; one row per player |
| D | `stage_d_ticket.jq` | Shadow leg rows with a ticket id → one row per ticket or slip |
| E | `stage_e_postmortem.jq` | Graded shadow leg rows → hit rate, gap to mid, Brier and void rate by status and flag |

Two build variants feed the back-tests: `build_hist_t60.jq` (as-of = tip − 60 min for every tracker leg) and `build_placed_ticket_legs.jq` (as-of = placement time for every ticket-leg).

### 4.2 Status-input contract (stage B input)

```
leg, tk, sd            leg id, ticker, side ("yes" / "no")
s                      sport (cbb and cfb are accepted and mapped to ncaab and ncaaf)
tip, asof              epoch seconds; tip may be null
cur, prev              latest and previous tracker row at or before asof, each
                       {t, a, b, cp, mp, mg, inj}; null when absent
look                   epoch of the latest logger run covering the sport, or null
pinj                   {label, t} from stage A2, or null
live_p, live_label     a live probability, or a ticket tag that marks the leg as live
optional               ticket, venue ("kalshi" / "dabble"), tag, ask_paid, stake, price, n, y, void, d
```

### 4.3 Feature definitions

```
sport            alias-mapped; rows outside nba, nfl, nhl, ncaab, ncaaf, mlb are dropped
cls              ticker with 4+ dash segments = player prop: "floor" if YES, "ceil" if NO;
                 else "tot" / "spr" by series name, else "ml"
prot             series name contains PROT;  prot_required = (cls == "floor")
player_key       ticker segments 2 and 3 (game + player), props only
min_to_tip       (tip - asof) / 60
phase            "pre" if min_to_tip >= 0; "tipping" if -15 <= min_to_tip < 0;
                 "live" below -15; "unknown" if tip is null
quote_change_age (asof - cur.t) / 60        minutes since the quote last CHANGED
look_age         (asof - look) / 60         minutes since the sport was last FETCHED
model_age_h      (asof - cur.mg) / 3600
p_ref            (cur.a + cur.b) / 2 if bid > 0, else cur.a
width            cur.a - cur.b (null without a bid)
last_change_kind "first" | "model_only" (ask and bid unchanged) | "px_up" | "px_dn" | "px_flat"
inj_label        pinj.label if stage A2 supplied one, else cur.inj
void_p           VOID_TABLE[sport][inj_label]; a listed label missing from the table
                 takes the Day-To-Day value; null when the sport has no label source
```

### 4.4 Flags, thresholds and status

Flags that set the status:

| Flag | Rule | Status | Why it bears status |
|---|---|---|---|
| `PHASE_LIVE_NO_LIVE_P` | phase is live, no live probability and no live tag | RED | The pre-game number is the wrong input in play (section 5.5) |
| `PHASE_TIPPING` | 0 to 15 minutes after scheduled tip | AMBER | Start time uncertainty |
| `PHASE_UNKNOWN` | no tip time on file | AMBER | Phase cannot be checked |
| `SPORT_NOT_TRACKED` | no logger run for the sport, or none in 24 h | AMBER | No quote, no model number, nothing to verify |
| `LOOK_STALE_90M` | last logger run 90 min to 24 h ago | AMBER | Logger outage |
| `NO_TRACKER_QUOTE` | sport is tracked, leg has no row | AMBER | Leg outside the modelled universe |
| `NO_MODEL_P` | row exists, `cal_p` is null | AMBER | No calibrated probability |
| `VOID_RISK_INJ` | player label is anything other than "Not listed" | AMBER | 36% void rate (section 5.4) |

Telemetry, logged but with no effect on status:

| Flag | Rule | Evidence that it is not a signal |
|---|---|---|
| `QUOTE_SETTLING` | changed in the last 35 min and the change was a price drop or first listing | −0.4 pp at 0.90+, SE 0.9 |
| `QUOTE_WIDE_5C` | width 4.5c or more | +0.3 pp, SE 0.8 |
| `MODEL_STALE_6H` | model stamp 6 h or older | −0.1 pp, SE 0.5; fires on all 1,310 legs this morning |
| `QUOTE_UNCHANGED_90M` | unchanged 90+ min while the logger kept looking | +0.9 pp, SE 0.4 |

`status` = RED if `PHASE_LIVE_NO_LIVE_P`; AMBER if any other status flag; else GREEN.

### 4.5 Fields the consumers read

| Consumer | Field | Values and meaning |
|---|---|---|
| Parlay builder | `builder_hint` | `ok`; `swap_player` (listed player: pick a different player, do not move to a tighter rung); `unverified` (no quote or model number to check against); `exclude` (RED) |
| Parlay builder | `p_use` | The tracker mid; null on RED. The mid beat `cal_p` on Brier in every cell of section 5.2 |
| Dabble 16-leg builder | player board rows: `builder_hint`, `void_p` | Join on player and team. A void re-tiers a Dabble slip onto fewer legs, so a listed player threatens the 16-leg structure |
| Pre-bet audit | `audit_check` | `BLOCK` (RED), `FLAG` (listed player, tipping window), `UNVERIFIED` (missing input), `PASS`. Same four words and rank as `prebet_audit.py` |
| Pre-bet audit | ticket row: `rule_flags`, `rule_check` | `DABBLE_NOT_16`, `YES_PROP_NOT_PROT`, `LEG_COUNT_MISMATCH` |
| Post-mortem | `result`, `void`, stage E table | Filled at settlement |

Every shadow row carries `action: "none"` and `stake_usd: 0`.

### 4.6 Void table (frozen 2026-12-27)

Estimator, as tested in the walk-forward of section 5.4: `(voids + 20 × base rate) / (player-games + 20)`, base rate 30/1,381.

| NBA label | Player-games | Voids | Raw rate | `void_p` in the table |
|---|---:|---:|---:|---:|
| Not listed | 1,334 | 13 | 1.0% | 0.0099 |
| Day-To-Day | 36 | 15 | 41.7% | 0.2756 |
| Questionable | 11 | 2 | 18.2% | 0.0785 |

The table is shrunk hard toward the base rate and under-predicted listed players in the forward folds (23% predicted, 35% realised on 31 player-games). The weight of 20 was fixed before the test and is left unchanged here. `void_p` on history rows before Dec 26 is in-sample and must not be scored there.

## 5. Results

### 5.1 Coverage, history panel at tip − 60 min

32,773 legs on 22 slate dates (NBA 15,686; NCAAB 14,626; NHL 2,461). 32,368 graded, 389 void, 16 ungraded. 31,060 graded legs had a quote in force at tip − 60 min.

| Status or flag | Legs |
|---|---:|
| GREEN | 29,719 |
| AMBER | 3,054 |
| `LOOK_STALE_90M` | 1,881 |
| `NO_TRACKER_QUOTE` (first quoted inside the last hour) | 1,315 |
| `VOID_RISK_INJ` | 523 |
| `SPORT_NOT_TRACKED` | 50 |
| telemetry: `QUOTE_UNCHANGED_90M` / `MODEL_STALE_6H` / `QUOTE_WIDE_5C` / `QUOTE_SETTLING` | 12,784 / 12,438 / 3,350 / 2,153 |

No history row is RED or tipping, because every row is evaluated an hour before tip.

### 5.2 Hit rate, calibration and Brier by status and flag

Legs with a mid of 0.90 or more:

| Cell | Legs | Mean mid | Hit rate | Hit − mid (pp) | SE (pp) | Brier, mid | Brier, `cal_p` |
|---|---:|---:|---:|---:|---:|---:|---:|
| All | 9,958 | 0.937 | 0.940 | +0.24 | 0.20 | 0.05615 | 0.05861 |
| GREEN | 9,446 | 0.937 | 0.940 | +0.28 | 0.21 | 0.05576 | 0.05823 |
| AMBER | 512 | 0.936 | 0.932 | −0.48 | 0.71 | 0.06344 | 0.06572 |
| `LOOK_STALE_90M` | 438 | 0.938 | 0.925 | −1.35 | three dates | 0.06912 | 0.07178 |
| `VOID_RISK_INJ` (settled legs) | 70 | 0.926 | 0.971 | +4.56 | 2.16 | 0.03126 | 0.03104 |
| `QUOTE_SETTLING` | 598 | 0.934 | 0.930 | −0.42 | 0.87 | 0.06514 | 0.06586 |
| `QUOTE_WIDE_5C` | 1,252 | 0.934 | 0.938 | +0.34 | 0.76 | 0.05815 | 0.06042 |
| `MODEL_STALE_6H` | 3,728 | 0.938 | 0.937 | −0.05 | 0.49 | 0.05825 | 0.06078 |
| `QUOTE_UNCHANGED_90M` | 4,265 | 0.940 | 0.949 | +0.91 | 0.42 | 0.04788 | 0.05109 |

All mids:

| Cell | Legs | Mean mid | Hit rate | Hit − mid (pp) | SE (pp) | Brier, mid | Brier, `cal_p` |
|---|---:|---:|---:|---:|---:|---:|---:|
| All | 31,060 | 0.828 | 0.834 | +0.61 | 0.19 | 0.12680 | 0.13185 |
| GREEN | 29,555 | 0.828 | 0.834 | +0.58 | 0.18 | 0.12692 | 0.13183 |
| AMBER | 1,505 | 0.824 | 0.835 | +1.08 | 1.18 | 0.12439 | 0.13232 |
| `VOID_RISK_INJ` (settled legs) | 315 | 0.817 | 0.832 | +1.47 | 2.82 | 0.12788 | 0.13194 |
| `LOOK_STALE_90M` | 1,185 | 0.825 | 0.835 | +0.93 | 1.52 | 0.12387 | 0.13293 |
| `QUOTE_SETTLING` | 2,128 | 0.826 | 0.825 | −0.08 | 0.82 | 0.13495 | 0.13929 |
| `QUOTE_WIDE_5C` | 3,298 | 0.825 | 0.840 | +1.46 | 0.78 | 0.11857 | 0.12849 |
| `MODEL_STALE_6H` | 12,235 | 0.821 | 0.828 | +0.75 | 0.41 | 0.13000 | 0.13465 |
| `QUOTE_UNCHANGED_90M` | 12,608 | 0.826 | 0.833 | +0.62 | 0.35 | 0.12457 | 0.13100 |

Reading:

- GREEN and AMBER are the same on hit rate. The status word must not be read as a hit-rate grade.
- The `LOOK_STALE_90M` cell at 0.90+ is NCAAB on three outage dates (Dec 14: 75 legs; Dec 18: 36; Dec 19: 327). Three clusters cannot carry a conclusion.
- `QUOTE_SETTLING` is still negative on NCAAB only (all mids: 639 legs, −4.5 pp, SE 1.8; at 0.90+: 238 legs, −2.6 pp, SE 1.8) and positive on NBA (+1.5 pp, SE 0.7, n 1,430). This is the open shadow lead from CLA-209, unchanged, and NCAAB is not placed on Kalshi under the current audit rule.
- The mid has a lower Brier score than `cal_p` in every row but one tiny cell. `p_use` is therefore the mid.

Status does separate void rates, through the label flag alone: 0.5% of GREEN legs voided (158 of 29,713) and 7.6% of AMBER legs (231 of 3,044).

### 5.3 Walk-forward: does any status cell improve on the mid?

For each feature, a shift per sport-and-cell is fitted on strictly earlier dates as `sum(hit − mid) / (n + 200)` and added to the mid. Test dates Dec 8–26 (17 dates).

| Cell model | Legs, mid 0.90+ | Brier, raw mid | Brier, shifted | Difference ×10⁵ | SE ×10⁵ |
|---|---:|---:|---:|---:|---:|
| One shift per sport (no feature) | 7,678 | 0.05483 | 0.05486 | +3 | 2 |
| status (GREEN / AMBER) | 7,678 | 0.05483 | 0.05485 | +2 | 3 |
| `LOOK_STALE_90M` | 7,678 | 0.05483 | 0.05485 | +2 | 2 |
| `VOID_RISK_INJ` | 7,678 | 0.05483 | 0.05486 | +3 | 3 |
| `QUOTE_SETTLING` | 7,678 | 0.05483 | 0.05486 | +3 | 3 |
| `QUOTE_WIDE_5C` | 7,678 | 0.05483 | 0.05488 | +5 | 3 |
| `MODEL_STALE_6H` | 7,678 | 0.05483 | 0.05492 | +9 | 4 |
| `QUOTE_UNCHANGED_90M` | 7,678 | 0.05483 | 0.05485 | +2 | 3 |

A positive difference means worse than the raw mid. Zero of eight improve. On all mids (24,031 test legs, raw mid 0.12671) the best cell is `QUOTE_SETTLING` at −5 (SE 5); nothing reaches z = −2. By sport, the status cell is +3 (NBA, 2,890 legs), 0 (NCAAB, 4,448) and +15 (NHL, 340).

### 5.4 Void probability by injury label

NBA only (the tracker carries no label for NHL or NCAAB). Dec 3–25, label in force at tip − 60 min, after the stage A2 roll-up. 1,489 player-games with an outcome; 108 had no row yet at tip − 60 (4 of them voided).

| Label | Player-games | Voided | Rate | Legs | Legs voided | Rate |
|---|---:|---:|---:|---:|---:|---:|
| Not listed | 1,334 | 13 | 1.0% | 13,252 | 132 | 1.0% |
| Day-To-Day | 36 | 15 | 41.7% | 376 | 159 | 42.3% |
| Questionable | 11 | 2 | 18.2% | 118 | 24 | 20.3% |
| Listed, either label | 47 | 17 | 36.2% (SE 7.0) | 494 | 183 | 37.0% |

By chronological third, player-games:

| Slates | Listed: voided / player-games | Rate | Unlisted: voided / player-games | Rate |
|---|---:|---:|---:|---:|
| Dec 3–10 | 5 / 12 | 41.7% | 4 / 438 | 0.9% |
| Dec 11–18 | 7 / 17 | 41.2% | 6 / 502 | 1.2% |
| Dec 19–25 | 5 / 18 | 27.8% | 3 / 394 | 0.8% |

Walk-forward test of a void-probability table (cells = label, estimator of section 4.6, fitted on strictly earlier dates; test dates Dec 8–25, 12 dates):

| Unit | Test rows | Voids | Brier, base rate | Brier, label table | Difference ×10⁵ | SE ×10⁵ | z |
|---|---:|---:|---:|---:|---:|---:|---:|
| Player-game | 1,134 | 24 | 0.02074 | 0.01814 | −260 | 92 | −2.8 |
| Leg | 11,285 | 252 | 0.02186 | 0.01903 | −283 | 216 | −1.3 |

Calibration of the walk-forward table, player-games: Not listed predicted 1.0%, realised 1.1% (n 1,094); Day-To-Day predicted 23.3%, realised 35.5% (n 31); Questionable predicted 6.1%, realised 11.1% (n 9). The leg-level standard error is wide because all of a player's legs void together; the player-game row is the honest unit.

Earlier decision time. Repeating the count with the label in force three hours before tip gives the same picture on fewer listed players: listed 10 voided of 34 player-games (29.4%; Day-To-Day 8 of 27, Questionable 2 of 7), unlisted 12 of 1,061 (1.1%). By third the listed counts are 5 of 12, 3 of 13 and 2 of 9. At that horizon 394 of the 1,489 player-games had no tracker row yet, and those voided 3.0% of the time (12 of 394), so "no label yet" is a mild risk of its own.

Effect of the player-level roll-up (stage A2):

| Leg's own row said | Player's freshest row said | Legs | Voided |
|---|---|---:|---:|
| Day-To-Day | Not listed | 36 | 0 |
| Not listed | Day-To-Day | 13 | 7 |
| Not listed | Questionable | 1 | 0 |
| no row yet | Day-To-Day or Questionable | 17 | 2 |
| no row yet | Not listed | 117 | 0 |

The cause is in `research/forward_tracker/ft_common.py` line 61: a row is appended only when ask, bid, `model_p` or `cal_p` changes. The injury label is not part of that test, so it can change without a new row.

Do listed players' legs lose when they play? No. Settled legs of listed players hit 83.2% against a mid of 81.7% (n 315); at a mid of 0.90+ they hit 97.1% against 92.6% (n 70, SE 2.2). By side, for the 30 listed player-games that were played: floors 98 of 115 (85.2%), ceilings 159 of 196 (81.1%); unlisted players: floors 4,044 of 4,972 (81.3%), ceilings 7,512 of 9,058 (82.9%). There is no sign that a listed player who plays makes NO ceilings safer.

What a void costs in a Kalshi Protected Picks combo is not measurable on disk: CLA-209 found that all 27 graded combos holding a void leg also held a miss.

### 5.5 Placed legs: phase at placement

11,130 ticket-leg rows from 294 tickets, Dec 1–26 (NBA 7,053; NHL 2,022; NCAAB 1,253; NFL 795; NCAAF 7). Rows below are unique legs within each group (leg and slate date, earliest placement in the group). "Hit − ask" uses the legs with a recorded ask.

| Phase at placement | Unique legs | With ask | Mean ask | Hit rate (all) | Hit − ask (pp) | SE (pp) | Dates |
|---|---:|---:|---:|---:|---:|---:|---:|
| Pre-game | 4,091 | 3,889 | 0.876 | 0.861 | −0.79 | 0.57 | 14 |
| Tipping (0–15 min after tip) | 207 | 140 | 0.900 | 0.836 | −5.74 | 2.42 | 2 |
| Live, no live label (RED) | 466 | 294 | 0.893 | 0.867 | −3.54 | 2.00 | 7 |
| Live, with a live label | 137 | 137 | 0.835 | 0.854 | +1.93 | 3.47 | 3 |
| Unknown (no tip on file) | 1,221 | 725 | 0.815 | 0.814 | −0.64 | 1.95 | 11 |

RED legs by sport: NBA 322 legs, −5.3 pp against the ask (SE 1.5, six dates); NCAAB 63, +2.2 (SE 3.7); NHL 81, 0.0 (SE 1.1). By period: Dec 1–17, 102 legs, +3.9 (one date with asks); Dec 18–24, 272 legs, −6.5 (SE 2.0); Dec 25–26, 92 legs, −3.4 (SE 2.1).

For the 227 RED legs with a tracker row, the last pre-game mid was 0.861 and they hit 87.2%. They were bought at about 0.89. The in-play price had moved up three points; the hit rate stayed where the pre-game number put it. Legs with a live label show no such gap.

The pooled RED shortfall against pre-game legs is about 2.7 points with a standard error near 2.1, so it is not established by this sample alone. The status rests on the logic (a pre-game probability is being used in play), with the data pointing the same way on NBA.

### 5.6 Ticket roll-up, in dollars

| Tickets | Count | Staked | Won |
|---|---:|---:|---:|
| With at least one RED leg | 45 | $140.92 | 0 |
| With no RED leg | 249 | $530.10 | 6 |
| Complete leg rows only, with RED | 34 | $97.37 | 0 |
| Complete leg rows only, no RED | 203 | $448.50 | 5 |

- Five tickets ($22.47) lost only on their RED legs; four of them ($19.98) were placed on Dec 25–26. That matches CLA-209's count for the four late tickets placed seconds after an all-legs BLOCK receipt.
- RED tickets by period: Dec 1–17, 7 tickets, $39.33; Dec 18–24, 21 tickets, $28.19; Dec 25–26, 17 tickets, $73.41.
- Zero wins in 45 is not evidence on its own: at the 2.5% win rate of the other complete tickets, 45 tickets produce no winner one time in three.
- CLA-209 reported 50 tickets and $160.51 on a wider definition (any unlabelled leg after tip). The 45 here use the 15-minute rule.
- 57 tickets have fewer leg rows than their declared leg count (missing placement stamps). One of the six "winners" is such a ticket (2 of 19 legs on file), so five wins is the safe count.

By the ticket's worst `audit_check`: BLOCK 45 tickets ($140.92, 0 won); FLAG 16 ($60.93, 0 won); UNVERIFIED 165 ($318.44, all 6 wins); PASS 68 ($150.73, 0 won). The word says how much of the ticket could be checked against a tracker quote, not how likely it is to win. Only 68 of 294 tickets (23%) were fully checkable; 2,934 ticket-legs had no tracker quote and 1,923 were in a sport the tracker was not covering.

Void exposure. 16 tickets held a listed player at placement. For the 21 tickets whose every player has a `void_p`, the probability that no player voids runs from 0.36 to 0.97, median 0.68. A 38-player combo of unlisted players has about a 31% chance of at least one void.

### 5.7 The *PROT rule flag

`YES_PROP_NOT_PROT` fires when a Kalshi ticket holds a YES player prop on a series without PROT in its name.

| Slates | Tickets | Tickets flagged | YES-prop ticket-legs | On a non-PROT series |
|---|---:|---:|---:|---:|
| Dec 1–17 | 152 | 84 | 766 | 766 |
| Dec 18–24 | 75 | 35 | 1,735 | 467 |
| Dec 25–26 | 67 | 37 | 1,551 | 303 |

Counting by leg date instead of ticket date, Dec 25–26 holds 268 such ticket-legs: 256 on builder-tagged tickets (29 of 59 tickets; NBA and NFL series) and 12 on two manually placed tickets. This report did not establish when the mandate took effect for each wave, so these are counts, not findings of fault. The binding check belongs to pillar 1 of the pre-bet audit; the ticket row repeats it so the post-mortem can count it.

### 5.8 Today's slate (Dec 27), frozen before first tip

As-of 09:22 AM PT; first tips 12:00 PM PT (NHL) and 12:30 PM PT (NBA).

| Sport | Legs | Games | Players | Last logger run | Model stamp age | Listed players | Board status |
|---|---:|---:|---:|---|---:|---:|---|
| NBA | 1,201 | 12 | 127 | 16 min ago | 9.4 h | 2 (20 legs) | OK |
| NHL | 109 | 7 | 95 | 16 min ago | 9.4 h | none knowable | NO_INJURY_LABELS |
| NFL, NCAAB, NCAAF, MLB | 0 | — | — | none | — | — | NOT_TRACKED |

- 1,290 legs GREEN, 20 AMBER, 0 RED. 296 legs have a mid of 0.90 or more (93 floors, 203 ceilings); 3 of those are on listed players.
- Listed: Stephen Curry (12 legs) and Anthony Davis (8 legs), both Day-To-Day, `void_p` 0.276 from the frozen table (raw Day-To-Day rate 41.7%). `builder_hint` is `swap_player` on all 20.
- `MODEL_STALE_6H` fires on every leg: the model files are generated once near midnight PT. A flag that is always on carries nothing, which is one more reason it is telemetry.
- Any NFL leg built today reaches the audit as `UNVERIFIED`: the tracker has not logged NFL or NCAAF at all, and NCAAB last on Dec 23.

Forward-test marker: `shadow_source_status_2026-12-27.jsonl` and `player_board_2026-12-27.jsonl` were written before any Dec 27 game started. With two listed players this slate cannot test anything alone; it is the first row of the forward sample in section 9.

### 5.9 The literal heading: scout source board

| Source group | Dec 17 | Dec 24 | Dec 26 |
|---|---|---|---|
| Reddit, 10 feeds | 2 refused (403), 8 skipped | same | same |
| Hacker News | 200 | 200 | 200 |
| arXiv | 200 | timeout | 200 |
| GitHub | 200 | 200 | 200 |
| Items fetched | 54 | 46 | 52 |

Reddit has returned nothing in three consecutive runs (0 of 30 feed fetches). The scout notes also record that web search was refused on Dec 26. The scout's reach is three sources. This affects idea flow only.

## 6. What this means for each target

| Target | Finding | Shadow action |
|---|---|---|
| Protected star floors (YES, *PROT) | Status flags do not move hit rate. A listed star voids 36% of the time and hits at or above his mid when he plays | `swap_player`; this is the standing "different player, not a tighter rung" rule applied to availability |
| Right-tail breakouts (NO ceilings) | Same void rate as floors. No sign that a listed player who plays makes ceilings safer (81.1% against 82.9%) | Same hint; no ceiling-specific rule |
| Extreme tail totals and spreads | Game-level legs carry no player label. Their status is phase and quote presence only, and most arrive unverifiable because the tracker does not cover NFL, NCAAF or game lines for NBA and NHL | `unverified`; score with the price, as the booster briefs already do |
| Dabble 16-leg accuracy | 16 unlisted players: 85.3% chance no leg voids. One Day-To-Day player: 62.4% (50.4% at the raw rate). One Questionable: 79.4% | Dabble builder reads the player board and swaps listed players |
| Combo multiplier efficiency | No status cell improves the mid, so none changes a multiplier. RED legs were bought about three points above the number they hit at | Exclude RED legs; no multiplier rule |
| Pre-bet audit and post-mortem | `audit_check` maps onto the audit's four verdicts; stage E gives the graded table by status and flag | Read-only; see tickets in section 10 |

## 7. Shadow-output schemas

All files are JSON lines. Suggested production location: `research/shadow/source_status/<slate>/`.

### 7.1 `cla272.source_status.v3` — one row per candidate leg, or per ticket-leg decision

| Field | Type | Meaning |
|---|---|---|
| `schema`, `asof_utc`, `slate` | string | Version, decision time, slate date (PT) |
| `leg`, `ticker`, `sport`, `side`, `cls` | string | Identity; `cls` is floor, ceil, tot, spr or ml |
| `prot`, `prot_required` | bool | Series is *PROT; leg is a YES player prop and so needs *PROT |
| `player_key`, `player`, `team` | string or null | Game + player token; names when the source has them |
| `ticket`, `ticket_tag`, `venue` | string or null | Set on ticket-leg rows; venue is kalshi or dabble |
| `tip_utc`, `min_to_tip`, `phase` | string, number, string | pre, tipping, live or unknown |
| `quote_changed_utc`, `quote_change_age_min` | string, number | When the quote last changed |
| `last_look_utc`, `look_age_min` | string, number | Latest logger run covering the sport |
| `model_generated_utc`, `model_age_h` | string, number | Model stamp on the latest row |
| `ask_paid`, `trk_ask`, `trk_bid`, `width` | number or null | Price paid (ticket-legs); tracker quote |
| `p_ref`, `p_model`, `p_live`, `p_use` | number or null | Tracker mid; `cal_p`; live probability; the number to score with (mid, null on RED) |
| `last_change_kind`, `d_mid` | string, number | Kind and size of the last change |
| `inj_label`, `inj_label_src`, `inj_label_age_min` | string, string, number | Label; `player_latest` or `own_row`; age of the row it came from |
| `void_p` | number or null | Probability the leg voids, from the frozen table |
| `flags`, `telemetry` | list | Status-bearing flags; logged-only flags |
| `status`, `audit_check`, `builder_hint` | string | Section 4.4 and 4.5 |
| `action`, `stake_usd` | string, number | Always `none` and 0 |
| `placed_stake_usd`, `ticket_price`, `ticket_n_legs` | number or null | Carried from the ticket for the post-mortem, in dollars |
| `void`, `result` | bool, 1/0 or null | Filled at settlement |

### 7.2 `cla272.player_status.v1` — one row per player on the slate

`schema, asof_utc, slate, sport, player_key, player, team, game, tip_utc, min_to_tip, inj_label, inj_label_src, inj_label_age_min, void_p, n_legs, n_floor, n_ceil, status, builder_hint, action`. This is the table the Dabble builder joins on player and team.

### 7.3 `cla272.source_board.v1` — one row per core sport

`schema, asof_utc, sport, n_legs, n_games, n_players, last_look_utc, look_age_min, model_generated_utc, model_age_h_min, model_age_h_max, first_tip_utc, min_to_first_tip, n_green, n_amber, n_red, n_live, n_tipping, n_no_quote, n_no_model_p, n_void_risk_legs, n_void_risk_players, inj_label_coverage, telemetry, board_status`. `board_status` is `NOT_TRACKED`, `LOOK_STALE`, `NO_INJURY_LABELS` or `OK`, in that order of precedence.

### 7.4 `cla272.ticket_status.v1` — one row per Kalshi ticket or Dabble slip

| Field | Meaning |
|---|---|
| `ticket`, `ticket_tag`, `venue`, `slate`, `asof_utc` | Identity |
| `n_legs`, `n_legs_declared` | Leg rows found; leg count the ticket claims |
| `n_green`, `n_amber`, `n_red`, `n_tipping`, `n_unverified`, `n_void_risk` | Leg counts |
| `n_players`, `n_players_void_p_unknown`, `exp_void_players`, `p_no_void` | Distinct players; players with no `void_p`; expected voided players; probability none voids |
| `n_yes_prop`, `n_yes_prop_not_prot` | YES player props; those not on a *PROT series |
| `sports`, `dabble_16_ok` | Sports present; true only for a Dabble slip of exactly 16 legs |
| `rule_flags`, `rule_check` | `DABBLE_NOT_16`, `YES_PROP_NOT_PROT`, `LEG_COUNT_MISMATCH`; BLOCK if any |
| `worst_status`, `audit_check` | Worst leg status; worst leg verdict |
| `action`, `stake_usd` | Always `none` and 0 |
| `placed_stake_usd`, `ticket_price`, `won`, `n_miss`, `n_miss_red` | Post-mortem fields, dollars |

### 7.5 `cla272.postmortem.v1` — one row per scope and key

`schema, scope (band|sport), key (status or flag), n_rows, n_graded, p_ref_mean, hit, gap_pp, gap_se_pp, brier_p_ref, n_model, brier_p_model, brier_p_ref_model_rows, n_outcome, n_void, void_rate`.

## 8. Unit-test examples

Fixtures live in `CLA-272_scripts/tests/`: 33 hand-built status inputs (32 expected rows, because the soccer row is dropped), five tickets and one small board set. The expected files (`fixture_expected_status.jsonl`, `fixture_expected_tickets.jsonl`, `fixture_expected_boards.jsonl`) were produced by running stages A2, B, C and D in jq on the fixture inputs; `test_cla272_source_status.py` asserts that the Python port returns the same rows. I checked the jq outputs below against the rules of section 4 by eye; every flag, status, verdict and hint value appears at least once.

| Case | Expected |
|---|---|
| Quote unchanged 105 min, logger ran 15 min ago | GREEN, PASS, telemetry `QUOTE_UNCHANGED_90M` |
| Price fell 10 min ago | GREEN, telemetry `QUOTE_SETTLING` |
| Width of 5c | GREEN, telemetry `QUOTE_WIDE_5C` |
| Model stamp 7 h old | GREEN, telemetry `MODEL_STALE_6H` |
| Last logger run 2 h ago | AMBER, UNVERIFIED, `LOOK_STALE_90M` |
| No logger run for the sport | AMBER, UNVERIFIED, `SPORT_NOT_TRACKED` |
| Sport tracked, leg has no row | AMBER, UNVERIFIED, `NO_TRACKER_QUOTE`, `p_use` null |
| `cal_p` null | AMBER, UNVERIFIED, `NO_MODEL_P` |
| Tip time missing | AMBER, UNVERIFIED, `PHASE_UNKNOWN` |
| Placed 5 min after tip | AMBER, FLAG, `PHASE_TIPPING` |
| Placed 40 min after tip, no live probability | RED, BLOCK, `exclude`, `p_use` null |
| Same, with `live_p` or a live tag | not RED |
| Day-To-Day on the leg's own row | AMBER, FLAG, `swap_player`, `void_p` 0.2756 |
| Older row Day-To-Day, player's fresher row Not listed | both legs GREEN, `inj_label_src` `player_latest` |
| Older row Not listed, player's fresher row Questionable | both legs AMBER, `void_p` 0.0785 |
| YES prop on a *PROT series | `prot` true, `prot_required` true |
| Spread and total legs (three ticker segments) | `cls` spr and tot, `player_key` null |
| `cbb` row; soccer row | sport ncaab; row dropped |
| No bid, or a bid of zero | `p_ref` equals the ask, `width` null |
| A listed label missing from the table ("Doubtful") | AMBER, FLAG, `void_p` 0.2756 (the Day-To-Day value) |
| NHL leg (no label source) | GREEN, `inj_label` null, `void_p` null |
| Dabble slip, 16 legs, one Day-To-Day player | `dabble_16_ok` true, `n_void_risk` 1, `audit_check` FLAG, `p_no_void` 0.624 |
| Dabble slip, 15 legs declared as 16 | `rule_flags` `DABBLE_NOT_16` and `LEG_COUNT_MISMATCH`, `rule_check` BLOCK |
| Kalshi ticket with one RED leg | `worst_status` RED, `audit_check` BLOCK |
| Kalshi ticket with a non-PROT YES prop | `rule_flags` `YES_PROP_NOT_PROT`, `rule_check` BLOCK |
| Clean Kalshi ticket, *PROT YES props and NO props | GREEN, PASS, `p_no_void` 0.961 |
| Board set | NBA `OK`, NHL `NO_INJURY_LABELS`, NCAAB `LOOK_STALE`, NFL, NCAAF and MLB `NOT_TRACKED`; one of four players `swap_player` |

When stage A2 has run, `inj_label_src` is `player_latest` on every labelled leg, including a player with a single leg; `own_row` appears only if stage A2 is skipped.

Parity coverage. The jq-produced expected files cover stages A2, B, C and D. Stages A, A1 and E have no parity fixture: the test file checks time parsing for A and the output shape for E, and the real outputs on disk (`in_today_2026-12-27.jsonl`, `postmortem_hist_t60.jsonl`) are the reference to compare against once Python runs. The test file holds 21 tests in four classes: parity (5), rule cases (10, including the `own_row` branch by direct assertion), tickets (2) and helpers (4, including half-away-from-zero rounding and keeping a zero through the null-default operator).

## 9. Promotion criteria

Nothing here is promoted by this report. The gates below apply to legs settled after 2026-12-27.

**The sidecar as a shadow feed (no behaviour change).** All of: the Python test file passes against the jq fixtures; seven consecutive slates with one leg file, one player board and one sport board each and no schema errors; the builders and the audit only read the files.

**`PHASE_LIVE_NO_LIVE_P` (RED).** No statistical gate; it marks a wrong input. The owner decision is whether an audit BLOCK binds the placer (ticket T1). Acceptance: on a replay of a slate's receipts, no placement follows a BLOCK without a logged override.

**`VOID_RISK_INJ` → `swap_player` in the builders.** All of:

1. At least 40 new listed player-games on at least 15 new slate dates.
2. Listed void rate of 15% or more, with a Wilson 95% lower bound of 10% or more, and at least ten times the unlisted rate.
3. The walk-forward label table beats the base rate on Brier at the player-game level, date-clustered z of −2.0 or lower.
4. Listed void rate of 10% or more in each chronological third.
5. Replacement cost: on shadow swaps, the replacement leg (best unlisted player of the same class at the same or a safer rung) has a mid no more than 1.0 point below the leg it replaces, on average.
6. For Kalshi only: at least 10 graded combos whose only non-hit leg was a void, so the dollar cost of a void under Protected Picks is known. Until then promote for Dabble first, where a void is known to re-tier the slip.

Stop rule: after 40 new listed player-games, a listed void rate under 8% retires the hint.

**`void_p` table.** Refit only at the gate above. The listed cells must sit within 5 points of the realised rate on 40 or more player-games before `p_no_void` is shown to a builder as a number rather than a rank.

**Telemetry flags.** Closed for NBA and NHL. CLA-182's bar stands for any reopening: 30 slate dates, 1,500 flagged legs at 0.90+, a 1.5 point shortfall against the mid at z ≤ −2.5, a walk-forward Brier gain at z ≤ −2.0, the same sign in each third, Holm correction. `QUOTE_SETTLING` on NCAAB keeps CLA-209's separate gate.

## 10. Proposed tickets for the owners (no code was changed)

| ID | Proposal | Evidence | Acceptance test |
|---|---|---|---|
| T1 | Make the audit's `zero_closed_settled_started` BLOCK binding unless the leg carries a live probability (carried from CLA-209) | 45 tickets, $140.92, none won; 4 tickets, $19.98, lost only on such legs on Dec 25–26 | Receipt replay shows no placement after a BLOCK without an override record |
| T2 | Add the injury label to the tracker's change test (`ft_common.py` line 61), or write a per-run player label file | 50 legs carried a wrong label at tip − 60; 7 of the 13 missed ones voided | A label change with no price change produces a row |
| T3 | Per-leg last-seen stamp in the tracker (carried from CLA-209) | Look age is known per sport only | Latest fetch time recoverable per leg |
| T4 | Extend tracker coverage, or a sidecar reader, to NFL and NCAAF ladders | 1,923 ticket-legs in untracked sports; every NFL leg today is unverifiable | NFL rows appear on the sport board |
| T5 | An availability label for NHL skaters and goalies | NHL board status is `NO_INJURY_LABELS`; `void_p` is null for 109 legs today | NHL legs carry a label |
| T6 | Dabble builder reads the player board and swaps listed players; pre-bet audit attaches the leg row to each receipt | Section 5.4; one Day-To-Day player cuts the no-void chance of a 16-leg slip from 85% to 62% | Shadow slips show zero listed players; receipts carry `audit_check` |
| T7 | Grade Dec 26 onward in the tracker results, voids included | `results.jsonl` held no Dec 26 ticker at 09:10 AM PT on Dec 27 | Void rows exist for Dec 26 |
| T8 | Replace the scout's Reddit feeds or drop them from the source list | 0 of 30 feed fetches in three runs | A run with a Reddit item, or a shorter source list |

## 11. Limits

- The Python port and its tests have not been executed. Only the jq stages ran.
- The history panel is scored at one decision time, tip minus 60 minutes. Builders often decide hours earlier, when fewer players are listed and labels are older.
- The void result rests on 47 listed player-games and 17 voids over 15 dates, NBA only. The effect is large, but the Day-To-Day and Questionable cells cannot be separated with confidence.
- Dec 26 voids are not on disk, so the void test ends on Dec 25. Dec 26 hit-or-miss labels come from a CLA-173 extract, not from the tracker's own grader.
- `void_p` on history rows is in-sample. The walk-forward rows of section 5.4 are the valid test.
- Look age is per sport. A leg can drop off the candidate list without any row saying so.
- A third of RED legs have no recorded ask, and the RED comparison has seven date clusters. The tipping-window figure comes from two dates.
- Ticket rows come from the CLA-175 ticket-leg extract; 57 tickets are missing leg rows, and `won` is computed on the rows present.
- The player-level label roll-up works across a slate's candidate legs. For a ticket evaluated alone it sees only that ticket's legs; production should look the player up on the slate's player board.
- The *PROT counts in section 5.7 do not account for when the mandate began.
- NFL, NCAAF, NCAAB and MLB legs have no tracker data today, so for those sports the prototype can report phase and nothing else.

## 12. Files

All under `research/claude_architect/reports/CLA-272_scripts/`.

| File | Content |
|---|---|
| `stage_a_normalise.jq` … `stage_e_postmortem.jq`, `build_hist_t60.jq`, `build_placed_ticket_legs.jq`, `adapter_hist.jq` | The executed stage programs |
| `cla272_source_status.py`, `test_cla272_source_status.py` | Python port and unittest (not executed) |
| `tests/` | Fixture inputs and jq-produced expected outputs |
| `stage_a_quotes_2026-12-27.jsonl` | 3,337 normalised quote rows for today's slate |
| `in2_today_2026-12-27.jsonl`, `in2_hist_t60.jsonl`, `in2_placed_ticket_legs.jsonl` | Status-input rows after stage A2 (the matching `in_*.jsonl` files are the same rows before it) |
| `in_hist_t180_nba.jsonl` | NBA legs with the row in force three hours before tip, for the robustness count in section 5.4 |
| `shadow_source_status_2026-12-27.jsonl` | 1,310 candidate-leg rows, today, as of 09:22 AM PT |
| `player_board_2026-12-27.jsonl`, `source_board_2026-12-27.jsonl` | 222 player rows; 6 sport rows |
| `shadow_hist_t60.jsonl` | 32,773 history rows at tip − 60 min with results |
| `shadow_placed_ticket_legs.jsonl`, `shadow_tickets_placed.jsonl` | 11,130 ticket-leg rows; 294 ticket rows |
| `postmortem_hist_t60.jsonl` | Stage E table for the history panel |
| `README.md` | File notes, contract, how to run each stage, analysis programs |
