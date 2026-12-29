# CLA-409 — Failure-mode and post-mortem review: time to throw vs opponent pressure (NFL-04)

**Worker:** Claude Architect (Worker 3) · **Written:** 2026-12-27 (PT) · **Status:** research / shadow only. Nothing promoted; no bets, RFQs, production edits, daemon restarts or commits.
**Scope:** NFL quarterback passing legs and receiver legs on settled real Kalshi tickets, plus Dabble sack-under legs. NFL-04 only applies to NFL, so the other five core sports do not appear. No soccer, tennis or UFC.
**Holdout:** I dropped every ticket that holds any leg dated 26DEC27 or later before using its outcome. The panel ends with games on 2026-12-26. I opened no Dec 27+ results.
**Evidence tags:** [M] measured in this session · [P] taken from a prior report (cited) · [J] my judgment.

---

## 1. Bottom line

1. **Time to throw × opponent pressure did not cause our ticket losses, and a veto built on it would have thrown away winners at the same rate as removing legs at random.** [M] Of the 688 unique graded QB/receiver legs (Oct 4 to Dec 26, 91 games), 219 (31.8%) carry a pressure tag (`SLOW_VS_HEAT`, or opposing defence QB-hit z ≥ 1). Of the 153 that missed, 50 (32.7%) were tagged, a lift of 1.03. Measured against price, tagged legs did slightly *better*: 83.0% hit vs 83.7% ask (141 legs), while untagged legs hit 79.8% vs 82.7% (352 legs).
2. **No pressure rule would have flipped a single settled ticket.** [M] Across 208 settled tickets with NFL legs, I tested every rule by removing its flagged legs. `SLOW_VS_HEAT` on receivers (R2), heat on any QB/receiver YES leg (R4) and slow-hold QBs (R5) each flipped **0** tickets. Lost tickets had a median of about 6 misses, and only 7 multi-leg tickets lost by exactly one leg. In just one of those 7 was the missed leg a QB or receiver leg: a 97c NO ceiling on Parker Washington (Nov 15), which no pressure tag fired on.
3. **The real failure mode is offence collapse.** [M] The single biggest group of unique QB/receiver misses (41 of 153; 38 of them in December) came from one offence failing as a block: the QB leg missed together with several same-offence receiver legs. Examples: KC on Dec 21 (5 of 9 legs missed, both QB legs), CHI on Dec 25 (6 of 8), CIN on Dec 26 (3 of 6). None of those three offences was pressure-tagged. CLA-315 already proposed a fix, the K4 caps (one QB floor per offence and never alongside its receivers; at most two receivers). Replayed on real tickets, the legs K4 removes hit **71.3% vs an 86.9% ask** (94 ticket-leg rows, 41 unique legs), against 78.4% vs 87.2% for the legs it keeps. That is the best ratio of saved misses to passed winners of any topic-linked rule (2.1 winners passed per miss saved, against 3.6 for removing at random).
4. **The second failure mode is `*PROT` YES legs under 96c, already documented elsewhere.** [M][P] Here they hit 70.9% vs an 88.4% ask (172 ticket-leg rows, 62 unique legs). `*PROT` legs at 96c+ hit 20 of 20 rows (8 unique legs). This is the same gap as CLA-315, CLA-394 and CLA-396. It is not driven by pressure: `*PROT` × heat on unique legs hit 87.0% vs 88.0%.
5. **The walk-forward test finds no gain beyond a global intercept.** [M] On 103 unique YES 80c+ legs (11 test dates, 19 games), a chronological cell shift on heat, slow hold, `*PROT` < 96c or `*PROT` improves Brier by only 0.0067 to 0.0090. A plain global shift improves it by 0.0062. Every t lies between −0.67 and −0.83. None is promotable, and the pressure cells add nothing over the intercept.
6. **Dabble:** nothing to fix in this lane. [P] The 30 NFL sack-under legs in 16-leg slips went 29 of 30. The one miss faced a QB with sack-rate z −0.83, so no tag fired. The 8 RISK-tagged legs all won, so a RISK veto would have passed 8 winners and saved 0 misses. NFL is also not in the Dabble builder (`DABBLE_SPORTS = ('nba','nhl')`).

**Recommendation [J]:** retire NFL-04 time to throw × pressure as a leg veto or haircut. Keep only the two fixes above, both owned by other briefs, plus the shadow post-mortem writer in section 6 so the null can be re-checked as data accrues. Nothing goes live until Blaine has seen it and said yes.

---

## 2. Data and method

### 2.1 Sources (all files; no SQLite)

| Source | Use | Rows |
|---|---|---:|
| `data/real_kalshi_combos.jsonl`, rows with `row_type = "leg_grades"`, `graded_complete = true` | Settled tickets: ticket ticker, `n_legs`, `n_miss`, per-leg `market_ticker`, `side`, `outcome`, `side_ask` | 208 tickets with ≥ 1 `KXNFL` leg and no leg ≥ 26DEC27 |
| `research/claude_architect/reports/CLA-315_scripts/nfl_graded_legs.jsonl` | Unique graded NFL QB/receiver legs with CLA-220 tags (`off`, `st`, `svh`, `hold` = hold_z, `dpr` = opposing def_qbhit_z) | 688 legs, 91 games, 493 with an ask |
| CLA-130 / CLA-220 / CLA-315 golden values | Historical box-model legs (2022–2026) used for the passed-winner side; Dabble sack-under grading | [P] |
| `research/discovery/niche_micro_stats_catalog.md` NFL-04 | Feature definition: PFF `avg_time_to_throw`, pressures; free twins | reference |

### 2.2 Feature definitions (frozen; from CLA-130/CLA-220, schema `cla220.nfl04.v1`)

- `hold_z`: the free hold-time twin, 0.5·z(carry share) + 0.3·z(sack rate) + 0.2·z(air-yard depth). It uses a strictly earlier last-8 window for the listed starter and tracks PFF time to throw at r = 0.76 over 37 QBs [P]. Weekly NGS time to throw is not readable here.
- `def_qbhit_z` (`dpr`): the opposing defence's QB-hit rate (QB hits made per opponent dropback) over a strictly earlier last-8 window, z-scored across teams. It tracks PFF pressure rate at r = 0.70 [P].
- `SLOW_VS_HEAT` (`svh`): `hold_z ≥ 0.5` and `def_qbhit_z ≥ 0.5`.
- Heat flag: `def_qbhit_z ≥ 1.0`. Slow flag: `hold_z ≥ 1.0`. `NO_QB_HISTORY`: no window for the listed starter.
- Family: series containing `PASS` → `qb`; `REC` → `rc` (receptions and receiving yards); `RSH`/`RRYDS` → rush; `KXNFLTD` → td; other `KXNFL` → game line.

### 2.3 Counterfactual design (two-sided)

For each rule, every flagged leg is removed from every settled ticket it appears on.
- **Saved misses:** flagged legs that missed (the missed-leg side).
- **Passed winners:** flagged legs that hit (the cost side; we would have given up their multiplier).
- **Flipped ticket:** a losing ticket in which every miss was flagged. It would have won at a lower multiplier.
- **Calibration of the removed set:** hit rate against mean ask, on unique legs and on ticket-leg rows. The ticket-leg weighting matters because one leg can sit on many tickets.

Leg-level tests use ask as the probability (CLA-184/274: the mid/ask is the leg probability to beat). Standard errors are clustered by game (date + teams).

### 2.4 Limits

- 604 of 688 unique legs have no placement stamp (timing unknown), and 195 have no recorded ask. Askless legs can be counted but not calibrated.
- Unique YES 80c+ legs with an ask: 139 from 32 games. Many cells rest on 3 to 9 games. Read every z with that in mind.
- `python3` and `jq -f` are refused in this runner. All numbers come from inline jq, and the Python port is unexecuted (section 6.4).

---

## 3. Where the misses came from

### 3.1 Ticket panel [M]

| | Count |
|---|---:|
| Settled tickets with NFL legs (≤ Dec 26) | 208 |
| Ticket legs (all sports) / NFL ticket legs | 6,831 / 2,428 |
| Misses (all legs) | 1,296 |
| QB-leg misses / receiver-leg misses | 52 / 222 (21.1% of all misses together) |
| Rush / TD / game-line / other-sport misses | 86 / 131 / 154 / 651 |
| Multi-leg tickets lost by exactly one miss | 7 |

Misses per ticket: 0:4, 1:12, 2:11, 3:18, 4:20, 5:24, 6:26, 7:27, 8:16, 9:13, 10:15, 11:10, 12+:12. The "1" bucket includes 5 single-leg NO tickets that lost. (For singles, `ticket_result` is the market result, not win/loss.)

**The one-miss tickets [M].** The deciding misses on the 7 multi-leg tickets that lost by one leg were:
- NBA assists YES 81c (Oct 29)
- NFL rushing YES 86c (Nov 22)
- NHL points NO 92c (Nov 28)
- NBA rebounds YES 61c (Nov 29)
- NFL receiving yards NO 97c (P. Washington, Nov 15, 56-leg ticket)
- NBA moneyline (Dec 7)
- NBA points YES (Dec 25)

Only one of these is a NFL-04 topic leg. It is a player NO ceiling, hold_z −0.22 and dpr +0.02, so no pressure tag fired on it.

### 3.2 Failure-mode classification of the 153 unique missed QB/receiver legs [M]

First matching mode wins, in the order listed:

| Mode | Definition | Misses | With ask | Mean ask | Pressure-tagged | In December |
|---|---|---:|---:|---:|---:|---:|
| FM3 player NO ceiling | topic leg on the NO side | 43 | 42 | 66c | 13 | 12 |
| FM1 offence collapse | offence-game with ≥ 3 unique YES legs, ≥ 3 misses, ≥ 1 QB miss | 41 | 20 | 82c | 9 | 38 |
| FM4 askless | no recorded ask | 36 | 0 | — | 16 | 16 |
| FM6 isolated | none of the others | 17 | 17 | 71c | 0 | 1 |
| FM5 pressure tag | `svh` or dpr ≥ 1, not caught above | 9 | 9 | 77c | 9 | 0 |
| FM2 `*PROT` < 96c | `*PROT` YES, ask < 0.96, not caught above | 7 | 7 | 84c | 3 | 7 |

FM3 is mostly a November problem: cheap NO legs on low receiving rungs (asks 15c to 31c), bought singly or in 3- to 4-leg combos on Nov 23–26. The standing order "no player NO ceiling traps" already covers it [J]. For context only: topic NO legs at 80c+ hit 91.3% vs an 89.8% ask (344 ticket-leg rows). That standing rule is Blaine's call and is not reopened here.

FM1 is the December problem, and it is where the topic-linked fix sits (section 4.3).

FM5, the mode this brief is named for, accounts for **9 misses**, all before December, at a mean ask of 77c.

### 3.3 The worst offence-games (unique YES 80c+ legs with ask) [M]

| Game | Offence | Legs | Misses | QB misses | hold_z | def_qbhit_z | `svh` |
|---|---|---:|---:|---|---:|---:|---|
| Dec 21 NE–KC | KC | 9 | 5 | 2 of 2 | −1.17 | 0.61 | no |
| Dec 25 GB–CHI | CHI | 8 | 6 | 1 of 1 | 0.68 | 0.05 | no |
| Dec 26 CIN–IND | CIN | 6 | 3 | 1 of 2 | −0.18 | 0.81 | no |
| Dec 26 WAS–MIN | WAS | 10 | 3 | 0 of 2 | 0.91 | 3.21 | **yes** |

Only WAS fits the pressure story, and its QB legs both hit; the three misses were receivers. Each of the three collapses hit an offence that was quick to slightly slow and not under heavy pressure. The pattern is an offence-wide shock (game script, weather or usage), not time to throw × pressure [J].

---

## 4. Two-sided counterfactuals

### 4.1 Leg-removal rules on 208 settled tickets [M]

The last column is passed winners per saved miss (lower is better). Removing every QB/receiver leg at random gives 3.58.

| Rule | Removes | Tickets touched | Legs removed | Saved misses | Passed winners | Flipped | To 1 miss | Winners/miss |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| U all topic | all QB + receiver legs | 137 | 1,256 | 274 | 982 | 15 | 3 | 3.58 |
| R1 | `*PROT` YES < 96c | 36 | 181 | 58 | 123 | 0 | 0 | 2.12 |
| R2 | `SLOW_VS_HEAT` receiver YES | 36 | 109 | 33 | 76 | 0 | 0 | 2.30 |
| R3 | `SLOW_VS_HEAT` QB/receiver YES | 37 | 125 | 33 | 92 | 0 | 0 | 2.79 |
| R4 | heat (dpr ≥ 1) QB/receiver YES | 67 | 266 | 68 | 198 | 0 | 1 | 2.91 |
| R5 | slow QB (hold ≥ 1) YES | 12 | 13 | 1 | 12 | 0 | 0 | 12.0 |
| R7 | `NO_QB_HISTORY` | 48 | 124 | 27 | 97 | 0 | 0 | 3.59 |
| R8 | QB YES with same-offence receiver YES (remove QB) | 48 | 101 | 34 | 67 | 1 | 0 | 1.97 |
| R9 | topic NO legs | 70 | 462 | 63 | 399 | 9 | 0 | 6.33 |
| R10 | topic YES < 90c | 75 | 393 | 104 | 289 | 1 | 1 | 2.78 |
| R11 | topic YES, no ask recorded | 30 | 283 | 87 | 196 | 5 | 2 | 2.25 |
| **R12 K4 caps** | CLA-315 K4 per offence, greedy by ask | 59 | 238 | 76 | 162 | 0 | 1 | **2.13** |
| R13 | per-offence cap of 2 topic YES legs | 50 | 165 | 45 | 120 | 0 | 0 | 2.67 |

The 15 "U all topic" flips break down as:
- 5 single NO legs at 15c to 21c
- 4 combos of 3 to 4 legs (Nov 23–26)
- the 56-leg Nov 15 ticket (one 97c NO ceiling)
- an 11-leg Nov 30 ticket with askless YES misses
- four Dec 20–25 tickets whose misses were all askless YES or `*PROT` legs

No pressure rule flips any of them.

### 4.2 Are the removed legs worse than their price? (YES 80c+, with ask) [M]

| Set | Ticket-leg rows | Unique legs | Hit | Mean ask | Gap (pp) |
|---|---:|---:|---:|---:|---:|
| All topic YES 80c+ | 381 | 142 | 76.6% | 87.1% | −10.5 |
| Heat (dpr ≥ 1) | 116 | 43 | 76.7% | 87.8% | −11.1 |
| `SLOW_VS_HEAT` | 78 | 21 | 76.9% | 88.5% | −11.6 |
| **K4-removed** | 94 | 41 | **71.3%** | 86.9% | **−15.6** |
| K4-kept | 287 | 123 | 78.4% | 87.2% | −8.8 |
| **`*PROT` < 96c** | 172 | 62 | **70.9%** | 88.4% | **−17.5** |
| `*PROT` 96c+ | 20 | 8 | 100% | 97.0% | +3.0 |
| Standard (non-PROT) | 189 | 74 | 79.4% | 84.9% | −5.5 |

Heat and `SLOW_VS_HEAT` legs miss exactly as often as the average topic leg against their price. A pressure veto removes average legs; K4 and the 96c rule remove worse-than-average legs.

### 4.3 Unique-leg calibration cells (YES 80c+ with ask; game-clustered z) [M]

| Cell | n | Games | Hit | Ask | Gap (pp) | z | Brier (ask) |
|---|---:|---:|---:|---:|---:|---:|---:|
| All | 139 | 32 | 77.7 | 86.7 | −9.0 | −1.80 | 0.1759 |
| `svh` | 21 | 5 | 81.0 | 88.2 | −7.3 | −0.83 | 0.1609 |
| not `svh` | 118 | 30 | 77.1 | 86.5 | −9.4 | −1.71 | 0.1785 |
| heat (dpr ≥ 1) | 42 | 9 | 88.1 | 87.4 | +0.7 | +0.10 | 0.1043 |
| cool (dpr < 1) | 97 | 28 | 73.2 | 86.5 | −13.3 | −2.41 | 0.2069 |
| slow (hold ≥ 1) | 24 | 9 | 95.8 | 87.8 | +8.0 | +2.19 | 0.0446 |
| quick (hold ≤ −1) | 17 | 3 | 70.6 | 88.1 | −17.5 | −0.93 | 0.2468 |
| `NO_QB_HISTORY` | 11 | 6 | 90.9 | 86.4 | +4.5 | +0.64 | 0.0765 |
| QB | 28 | 12 | 75.0 | 88.2 | −13.2 | −1.56 | 0.2051 |
| receiver | 111 | 31 | 78.4 | 86.4 | −8.0 | −1.56 | 0.1685 |
| `*PROT` | 68 | 7 | 72.1 | 87.6 | −15.6 | −2.43 | 0.2184 |
| `*PROT` × heat | 23 | 3 | 87.0 | 88.0 | −1.0 | −0.11 | 0.1139 |

By ask band (all sides):

| Band | n | Hit | Ask | z |
|---|---:|---:|---:|---:|
| `*PROT` YES 80–90c | 45 | 66.7 | 84.7 | −2.29 |
| `*PROT` YES 90–96c | 17 | 76.5 | 92.1 | −1.65 |
| `*PROT` YES 96c+ | 6 | 100 | 97.0 | — |
| Standard YES 80–90c | 59 | 81.4 | 84.5 | −0.54 |
| NO 80–90c | 94 | 87.2 | 84.2 | +1.14 |
| NO 90–96c | 87 | 94.3 | 92.6 | +0.67 |

**The sign runs against the hypothesis.** On real legs, heavy-pressure and slow-hold legs did *better* than price, and "cool" matchups did worse. The heat cell is concentrated: BUF–DEN Dec 25 went 16 of 16 and LAR–SEA Dec 25 went 7 of 7. The cool cell's shortfall is the three collapses in 3.3. The unique-leg and ticket-weighted heat cells disagree (+0.7 vs −11.1 pp) because WAS–MIN Dec 26 legs were copied onto many tickets. I read this as a game-level effect, not a pressure effect [J].

Askless YES legs (no calibration possible): heat 48 of 73 (65.8%, 23 games) vs cool 83 of 115 (72.2%), z ≈ −0.9 without clustering. Null.

### 4.4 Passed-winner side on the larger historical population [P]

These are box-model legs, 2022–2026 walk-forward, from CLA-130/CLA-220:
- **Receiver YES floors at 90%+ tagged `SLOW_VS_HEAT`:** 412 legs hit 89.6% vs 93.0% predicted (z −1.9; walk-forward shift t −0.8). A veto would pass about 369 winners to save about 14 misses beyond what the model expects.
- **QB floors × `SLOW_VS_HEAT`:** 386 legs, 91.5% vs 93.4%, z −0.7. The walk-forward shift worsens Brier.
- **Defender sack-under, RISK tag:** 94.9% vs 96.4% on 90%+ legs. The frozen `qsk_z` delta helped Brier (t −3.2) but shrank every season (2026 alone t −0.8). On the 30 real Dabble legs: 29 of 30 hit, and the 8 RISK legs went 8 of 8.
- CLA-130: 212 add-on tests of time to throw × pressure on QB rungs, receiver rungs and tail-total/alt-spread classes found none at t ≤ −2 and 15 at t ≥ +2. That is noise in both directions.

---

## 5. Walk-forward test [M]

Design: unique YES legs with ask ≥ 0.80, ordered by game date. For each test date with at least 20 earlier legs, shift = Σ(y − ask)/(n + 20) over earlier legs in the same cell, and p = clamp(ask + shift, 0.01, 0.99). Only information from before the test date is used. The comparison is a paired Brier difference against the ask, game-clustered t.

| Model | Cell | Brier | ΔBrier vs ask | t |
|---|---|---:|---:|---:|
| m0 | ask | 0.17575 | — | — |
| m1 | global intercept | 0.1696 | −0.00616 | −0.81 |
| m2 | heat (dpr ≥ 1) | 0.1690 | −0.00673 | −0.82 |
| m3 | slow (hold ≥ 1) | 0.1667 | −0.00902 | −0.83 |
| m4 | `*PROT` and ask < 0.96 | 0.1678 | −0.00794 | −0.81 |
| m5 | `*PROT` | 0.1691 | −0.00663 | −0.67 |

The test covers 103 legs, 19 games and 11 dates (Nov 2 to Dec 26), with a 77.7% hit rate. Every model gains about what the global intercept gains, which is the December regime shortfall that CLA-394 documents. The pressure cells (m2, m3) add 0.0006 to 0.0029 beyond m1, well inside noise. Nothing approaches the promotion bar of forward t ≥ 3.0.

---

## 6. What to implement (shadow only)

### 6.1 Fixes ranked by evidence

| # | Fix | Owner brief | Evidence here | Action |
|---|---|---|---|---|
| F1 | K4 per-offence caps: one QB floor per offence and never with that offence's receivers; at most two receivers per offence per ticket; greedy by ask | CLA-315 | Removed legs 71.3% vs 86.9% ask (94 rows / 41 unique); 2.13 winners passed per miss saved; FM1 = 41 of 153 misses; CLA-315 QB×receiver residual rho 0.135, z 3.4 [P] | Keep in shadow; most useful topic-linked fix. Replay forward. |
| F2 | `*PROT` YES only at 96c+ | CLA-394 / CLA-396 / CLA-315 | 70.9% vs 88.4% under 96c; 20/20 at 96c+ (8 unique, 3 games) | Already queued elsewhere. CLA-394 shows the same shortfall on standard YES, so treat it as a regime gate, not a `*PROT` defect. |
| F3 | Pre-bet audit field: `offence_stack_count` (topic YES legs per offence per ticket) and wave-level copies of each offence group | this brief | Collapses were copied across tickets (instance-weighted heat −11.1 pp vs unique +0.7 pp) | Shadow audit field (6.3). |
| F4 | Retire the pressure veto/haircut (`SLOW_VS_HEAT`, heat, slow-hold) for QB/receiver YES legs | this brief | Lift 1.03; tagged legs 83.0% vs 83.7% ask; 0 flips; walk-forward adds nothing | Do not build. Keep the tags in the post-mortem log only. |
| F5 | Dabble NFL sack-unders: no change | CLA-220/315 | 29/30; RISK 8/8 | NFL is dormant in the builder; leave D1–D5 dormant. |

### 6.2 Post-mortem pseudocode (runs after settlement; never feeds a live decision)

```
for ticket in settled_tickets where max_leg_date < HOLDOUT_START:
    legs = enrich(ticket.legs, cla220_tags)               # join on (ticker, side)
    k4_rm = k4_removed(legs)                               # CLA-315 caps, greedy by ask
    for leg in legs where family in {qb, rc}:
        row = base_fields(leg) + tags(leg)
        row.k4_would_remove = leg in k4_rm
        row.prot_sub96      = leg.prot and leg.ask < 0.96
        row.pressure_tag    = leg.svh or leg.def_qbhit_z >= 1.0
        if leg.outcome == miss:
            row.failure_mode = first_match(
                FM3 if leg.side == no,
                FM1 if offence_game(leg).yes_legs >= 3 and .misses >= 3 and .qb_misses >= 1,
                FM2 if row.prot_sub96,
                FM4 if leg.ask is null,
                FM5 if row.pressure_tag,
                FM6)
        emit(row)                                          # promoted=false, decision_used=false
    emit_ticket_counterfactuals(ticket, rules=[R1..R13])   # saved misses, passed winners, flip
```

The prototype is `CLA-409_scripts/postmortem_nfl04.py` (standard library; `enrich`, `k4_removed`, `qb_hub_removed`, `offence_cap2_removed`, `counterfactual`, `failure_mode`, `shadow_rows`, `walk_forward_shift`, `clustered_t`, `--selftest`).

### 6.3 Shadow-output schema `cla409.nfl04.postmortem.v1` (one row per settled QB/receiver ticket leg)

| Field | Type | Definition |
|---|---|---|
| `schema` | str | `"cla409.nfl04.postmortem.v1"` |
| `built_at_utc` | str | Writer timestamp; must be after the ticket's last leg settled |
| `ticket`, `ticket_n_legs`, `ticket_n_miss` | str, int, int | From the `leg_grades` row |
| `leg_ticker`, `side`, `family`, `prot`, `ask`, `outcome` | | Leg facts; `ask` is `side_ask` (nullable) |
| `offence` | str | CLA-220 offence code (nflverse; `JAC`↔`JAX`, `LA`↔`LAR` mapping as in CLA-315) |
| `hold_z`, `def_qbhit_z`, `slow_vs_heat` | float, float, bool | CLA-220 tags as of before kickoff (nullable) |
| `pressure_tag` | bool | `slow_vs_heat` or `def_qbhit_z ≥ 1.0` |
| `k4_would_remove` | bool | CLA-315 K4 greedy cap would drop this leg from this ticket |
| `prot_sub96` | bool | `*PROT` YES with ask < 0.96 |
| `failure_mode` | str or null | FM1–FM6 for misses, else null |
| `promoted`, `decision_used` | bool | Always `false` |

The ticket-level companion row (`cla409.nfl04.postmortem_ticket.v1`) holds, per rule: `saved_misses`, `passed_winners`, `flipped`, `to_one_miss`, and `price_mult` (the product of the asks of removed winning legs, i.e. the payout factor given up).

### 6.4 Promotion criteria (none met today)

A rule from this brief may go to Blaine for review only if **all** of the following hold:
1. **Forward t ≥ 3.0** on post-Dec 26 settled legs, from paired Brier vs ask clustered by game, with the global-intercept model (m1) as the comparator rather than the raw ask.
2. At least 300 unique legs from at least 40 games in the forward window, and the effect is present in at least three of four forward fortnights.
3. On tickets, the removed legs' hit rate is at least 5 pp below their mean ask, **and** passed winners per saved miss is at least 1.0 lower than random removal over the same tickets.
4. The rule is counted in the multiple-testing ledger and survives Holm correction across this brief's looks. A paper test on single contracts comes first, and the untouched holdout stays sealed until Blaine opens it.

Only F1 (K4) is a candidate. The pressure rules (R2–R5) are closed unless a forward test overturns sections 4 and 5.

### 6.5 Multiple-testing ledger entry

This brief made 52 tested looks: 13 ticket-removal rules (C1/C1b), 34 calibration cells (C2) and 5 walk-forward models (C3). It also made one descriptive failure-mode tabulation (C6), which is not a test. The strongest single result, `*PROT` YES 50–80c (z −3.5, 7 legs, 2 games), is a known effect and is not counted as a discovery. No pressure-linked look reached |z| ≥ 2.5. Nothing is promoted.

---

## 7. Answers by priority area

| Priority | Answer |
|---|---|
| Protected star floors | Pressure tags do not separate `*PROT` hits from misses (`*PROT` × heat 87.0% vs 88.0% ask). The 96c line does (F2). Keep Protected Picks on every ticket and `*PROT` on every YES player prop. |
| Right-tail breakouts | No real right-tail QB/receiver legs in the panel to test. Historical slow-hold NO ceilings over-hit (+2.9 pp, z 3.5 [P]) because of carry share, not pressure, and they fail walk-forward. |
| Independent extreme tail-total/spread boosters | CLA-130 found time to throw × pressure null on tail-total/alt-spread classes [P]. Cross-offence and cross-game residual correlation is about 0 (CLA-315: 0.004), so boosters stay independent of these legs. |
| Dabble 16-leg accuracy | NFL sack-under legs 29/30; RISK 8/8. No veto. Slips stay exactly 16 legs; NFL is not in the builder. |
| Combo multiplier efficiency | K4 gives up the least multiplier per miss saved among topic rules (2.13 winners per miss vs 3.58 at random). Pressure rules give up as much as removing at random. If a safer rung on a player is at its cap, switch to a different player rather than drop to a tighter rung. K4 already forces a switch to another offence. |
| Pre-bet / post-mortem auditing | Add `offence_stack_count` and wave copies to the audit (F3); write the post-mortem rows in 6.3 after every settlement; keep pressure tags as log-only context. |

Stakes in any later paper test are in dollars (for example $1.00 single contracts), never units.

---

## 8. Reproduction

Every command is in `CLA-409_scripts/README.md`. Outputs are copied verbatim in `CLA-409_scripts/results_cla409.json` and `CLA-409_scripts/leg_cells.jsonl`. Inputs are `data/real_kalshi_combos.jsonl` (leg-grade rows, read-only with grep and jq) and `CLA-315_scripts/nfl_graded_legs.jsonl`. No database was opened.

Known gaps:
1. Timing is unknown for 88% of legs.
2. Askless legs (195 unique) cannot be calibrated.
3. The Python port has not been executed. Run `python3 postmortem_nfl04.py --selftest`, then the full command, and diff against `results_cla409.json`.
4. C1 ran before a jq `false // null` coercion was fixed in the enrichment. Only `svh` was affected, and only R2/R3 read it, with `== true`, so C1 is unchanged.
