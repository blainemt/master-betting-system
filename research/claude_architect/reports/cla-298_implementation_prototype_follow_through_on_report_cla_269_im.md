# CLA-298 — Implementation prototype: follow-through on CLA-269 (all-sport booster engine, GB-145 section 4)

**Date:** 2026-12-27 (session from 2:05 PM PT). **Worker:** Claude Architect, worker 7.
**Reference input:** `research/claude_architect/reports/cla-269_implementation_prototype_4_blueprint_all_sport_booster_engin.md` and its folder `CLA-269_scripts/`.
**Status:** shadow prototype. Nothing here places a bet, sends an RFQ, opens a database or edits production code.
**Holdout:** no result for a game dated Dec 27, 2026 or later was opened. Every graded number stops at Dec 26.
**What ran:** every number in this report came from single-line inline `jq` on JSONL files. The runner refused `python3 -c "print(1)"` at 2:05 PM PT, so the Python port and its tests are saved beside the report and have **not** been executed (section 5.3).

All files named below are under `research/claude_architect/reports/CLA-298_scripts/` unless a longer path is given. "Points" are percentage points. Standard errors are clustered by slate date.

## Executive summary

CLA-269 built the engine and listed what it had not tested. The largest gap was timing: its replay priced each leg at that leg's own last quote before tip, while a real ticket is built once, before the first game. This brief closes that gap, adds a dollar cap per player or game family, fixes the audit defect CLA-269 reported, and reads the first real-ask sample of team-tail legs outside NCAAB.

1. **The engine holds up when every leg is priced at one build time.** Building 30 minutes before the slate's first tip, from quotes logged by then, gave 128 tickets on 17 slates (Dec 3–26). 74 were clean (57.8%) against 56.2% predicted (slate-clustered SE 4.5 points). Mean misses were 0.48 against 0.56 expected. At $5 per ticket, $640 staked returned $614.73 at posted prices. CLA-269's last-quote replay on the same slates had 79 of 136 clean.
2. **Waiting for later quotes buys nothing measurable.** On 3,455 core-tier legs, the Brier score at the build quote and at the last quote before tip is the same (0.0660). The mean move between the two is 0.5c, and 44 legs (1.3%) moved 3c or more. Legs whose ask later fell below 90c still hit 90.4% against a build probability of 89.2%.
3. **Concentration in real tickets is the largest avoidable loss found here.** On 10 of the 16 slates with four or more real tickets, one player or game family missed on tickets carrying at least half of that slate's stake. On Dec 26 one player sat on 30 of 38 tickets, with $163.87 of the slate's $203.65 riding on him. Across Dec 3–26, $349.50 of the $661.14 staked sat on tickets where the slate's single worst unit missed.
4. **The v2 assembler caps dollars per unit and switches player when the cap binds.** It reads what is already held, skips a capped player entirely and never offers that player's tighter rung. Replayed against the real holdings, it still built calibrated tickets: 66 of 116 clean against 58.8% predicted with a $10 cap.
5. **Team tails outside NCAAB, first real-ask reading.** 348 unique placed legs (NBA, NHL, NFL and one NCAAF leg; Dec 8–26) hit close to their asks: 93.7% at a 92.3c ask in the core tier, 84.2% at 84.7c in the filler tier. By class the picture splits. Tail-total NO legs hit 121 of 129 against an 87.2c ask (+6.6 points, SE 3.5, z = 1.9). Alt-spread NO legs hit 110 of 135 against 86.3c (−4.8 points, SE 5.8). Neither clears the bar for a rule. Tail-total NO is the one lead worth a forward test.
6. **Audit fix confirmed.** With the 0.000001 tolerance, all 128 default engine tickets pass their own audit; under CLA-269's strict test one would have been flagged. The verdicts on the 277 real tickets are unchanged: 190 block, 87 warn, 0 pass.
7. **Quote age is a monitor, not a filter.** Legs whose last logged quote was more than two hours old at build time ran 1.0 point worse than fresh ones at a 30-minute lead and 1.7 points better at a 3-hour lead. No consistent effect.
8. **Dabble: the per-event cap does not matter.** A cap of 4 and no cap give the same hit rate (69.0% and 69.2%). Caps of 3 or lower block slates without raising accuracy. The selector stays as CLA-269 wrote it.
9. **Dec 27.** A second set of eight shadow tickets, built from quotes logged by 11:30 AM PT, is saved ungraded (66 legs; 60.7 leg hits and 4.0 clean tickets predicted). Results stay unopened under the holdout lock, so CLA-269's forward seed is still ungraded too.

**Recommendation:** adopt the one-build-time convention and the per-unit dollar cap in shadow from the next slate, and add the per-unit exposure table to the pre-bet audit now, as a warning. Paper-test tail-total NO legs on single contracts against section 9. Nothing here supports raising stakes: an engine ticket still costs about 4% of stake at posted prices.

## 1. Scope and standing rules

- Six core sports only: NBA, NFL, NHL, NCAAB, NCAAF, MLB. NCAAB never goes on a Kalshi ticket. The build-time replay excludes NCAAB altogether.
- `*PROT` is mandatory on every YES player prop; every ticket row carries `checks.protected_picks: true`.
- Dabble slips are exactly 16 legs or a block.
- When a safer ceiling rung is at its exposure cap, the assembler moves to a different player. Section 6 shows the unit test.
- Leg hit probability and calibration come first. Payout is reported in dollars and never used to admit a leg.
- Research only. No research change goes into live tickets until the owner has seen it and said yes. Promotion needs a forward t-statistic of 3.0 or more, an entry in the multiple-testing ledger and a paper test on single contracts (section 9).
- Results for games from Dec 27, 2026 onward were not opened.

## 2. What CLA-269 left open, and what this brief did

| CLA-269 limit (its section 11) | This brief |
|---|---|
| Each leg priced at its own last pre-tip quote, not one build time | Closed. Stage 0 picks each leg's last quote before one slate build time; stages 1 and 2 re-run on it (sections 7.1–7.5) |
| Live legs not screened | Closed. `live_leg_unmodeled` blocks any leg whose tip is at or before the build time; the audit treats it as a hard block |
| Audit budget test stricter than the assembler's | Closed. Audit v2 uses the same 0.000001 tolerance (7.7) |
| No real-ask test of team tails outside NCAAB | Partly closed. 348 placed legs read (7.8). Backward-looking and selected by the production builder, so the module stays in shadow |
| Copy cap of 1 inside the engine, no view of tickets already placed | Closed in the prototype. Exposure ledger and a dollar cap per unit (7.6) |
| Dabble per-event cap of 4 not fitted | Tested. No effect; kept (7.9) |
| Dec 27 forward seed ungraded | Still ungraded. The holdout lock forbids opening Dec 27 results |
| Python port not run | Still not run. Python is refused in this runner |
| Thresholds chosen on overlapping data | Unchanged. No threshold was re-fitted here |
| `*PROT` haircut below 96c rests on six dates | Unchanged. No new `*PROT` data before Dec 27. Real placed legs agree in sign (7.8) |

## 3. Data

| Source | Rows | Used for |
|---|---:|---|
| `research/forward_tracker/log.jsonl` | 226,794 quote rows, Dec 2–27 | Quote history. `ft_slim.jsonl` keeps the 103,384 non-NCAAB rows logged before their own tip |
| `CLA-269_scripts/eng_legs_panel.jsonl` | 34,514 scored sides, Dec 3–26 | Leg keys (class, unit, ladder) and outcomes |
| `CLA-269_scripts/shadow_legs_20261227.jsonl` | 1,295 sides | Leg keys for Dec 27 (no outcomes) |
| `CLA-269_scripts/audit_legs_replay.jsonl` | 10,953 ticket-legs on 277 real tickets, Dec 3–26 | Exposure ledger, audit v2, team-tail sample |
| `CLA-269_scripts/shadow_tickets_replay.jsonl` | 1,049 engine tickets | The last-quote replay, for comparison |
| `CLA-111_scripts/wf_legs.jsonl` | 962 graded Dabble legs (NBA 476, NHL 446, NFL 40) | Per-event cap test |

What the build-time replay covers: NBA and NHL prop NO ceilings (module M2). The tracker logs no team markets and no `*PROT` tickers, so modules M1 and M6 have no build-time test here. 134 build-time quotes had no key row in the panel and were dropped (18,741 quotes, 18,607 scored legs).

Folds are chronological: F1 Dec 3–10, F2 Dec 11–18, F3 Dec 19–25, F4 Dec 26.

## 4. Definitions and thresholds added in v2

Everything in CLA-269 section 4 stands unless listed here.

### 4.1 Build time and the as-of quote

| Term | Definition |
|---|---|
| Slate | The Pacific date of the leg's tip |
| First tip | The earliest tip among the slate's non-NCAAB legs in the quote log |
| Build time `tb` | First tip minus the lead. Default lead 30 minutes; 180 minutes run as a check |
| As-of quote | The leg's last logged quote at or before `tb`. A leg first quoted after `tb` is not available to the build |
| `age_min` | Whole minutes from the as-of quote to `tb` |
| `own_lead_min` | Whole minutes from the as-of quote to the leg's own tip |

Across the 20 slates in the log (Dec 27 included), the build time at a 30-minute lead was 3:30 PM PT on 12, 9:30 AM on 4, 11:30 AM on 3 and 8:30 AM on 1. On early-build slates a late game is quoted up to 11 hours before its tip. The median quote age per slate ran from 15 to 83 minutes.

### 4.2 Leg row changes (stage 1 v2)

| Field or rule | Definition |
|---|---|
| `a`, `b`, `w`, `p_engine`, `kappa`, `tier` | Computed from the as-of quote by the CLA-269 rules (mid as probability; core 90–97c; filler 80–89c; watch 98c; width 5c or less) |
| `block: live_leg_unmodeled` | Tip at or before `tb`. The leg is `out` |
| `monitors: stale_quote_120m` | `age_min` above 120. Logged; does not change the tier |
| `t`, `tip`, `tb`, `age_min`, `own_lead_min`, `lead` | Timing of the quote used |
| `a_last`, `b_last`, `p_last`, `tier_last` | The same leg at its last pre-tip quote, kept for the comparison in 7.3. Not available at build time and not used by any rule |

### 4.3 Assembly changes (stage 2 v2)

| Setting | Default | Meaning |
|---|---|---|
| `max_age` | 120 minutes | Pool keeps legs with `age_min` at or under this. Null turns it off. In live use the builder requotes every leg, so this only fires when a quote feed fails |
| `stake` | $5 | Dollars per ticket |
| `unit_cap` | null in the replay; $10 proposed | Most dollars that may ride on one unit (`ukey`: a player, or a game's margin, team total or game total) across tickets already held plus engine tickets |
| `held` | from exposure rows | Dollars already riding on each unit for the slate |

Copies allowed for a pool leg = the smaller of the copy cap and floor((`unit_cap` − held dollars) ÷ `stake`). If that is zero the unit is skipped and counted in `capped_units_skipped`. The pool holds one leg per unit, each player's safest rung, so the next leg taken is always a different player. A capped player's tighter rung is never in the pool.

Rank, miss budget (0.69), one leg per game, copy cap 1, at most 16 legs and the 4-leg minimum are unchanged.

### 4.4 Exposure ledger (stage 4b) and audit v2 (stage 4)

Exposure row, one per slate and unit: `dollars` = the summed stake of every ticket holding a leg on that unit; `tickets` = how many tickets; `missed` = 1 if any of those legs missed (filled after grading).

Audit v2 reads either ledger legs or engine ticket rows. Changes from CLA-269:

| Result | Change |
|---|---|
| `BLOCK` | Adds `live_leg_unmodeled` (a leg whose tip is at or before the ticket's build time) |
| `WARN` | Miss budget test is now expected misses above 0.69 + 0.000001. Adds `stale_quote_legs` |
| `PASS` | As before |

## 5. Prototype

### 5.1 Stages

| Stage | File | Input → output |
|---|---|---|
| 0a | command in `README.md` | quote log → `ft_slim.jsonl` (non-NCAAB, pre-tip) |
| 0b | `stage0_asof_select.jq` | slim quotes → one row per leg and lead: `asof_quotes.jsonl` |
| 1 | `stage1_rescore_v2.jq` | as-of quotes + keyed leg rows → `cla298.booster_engine.leg.v2` |
| 2 | `stage2_build_v2.jq` | leg rows (+ exposure rows) → `cla298.booster_engine.ticket.v2` |
| 4 | `stage4_audit_v2.jq` | ledger legs or ticket rows → `cla298.booster_engine.audit.v2` |
| 4b | `stage4b_exposure.jq` | ledger legs → exposure rows |
| 5 | `CLA-269_scripts/stage5_dabble16.jq` | unchanged |

Stage 1 v2 takes its keys (class, module, unit, ladder) from rows already scored by CLA-269's stage 1. A live feed would run the CLA-262 `vet` stage on the raw quote first, as CLA-269 does.

### 5.2 Core logic

```
asof_select(quotes, lead_min):                      # stage 0b
    for each slate d:
        tb = min(tip of the slate's legs) - lead_min
        for each leg:
            q = last quote with q.t <= tb           # absent if first quoted after tb
            emit q + {tb, age_min, own_lead_min}

rescore(keys, q):                                   # stage 1 v2
    price rules of CLA-269 stage 1 on (q.a, q.b)
    if q.tip <= q.tb:      block    += ["live_leg_unmodeled"]
    if q.age_min > 120:    monitors += ["stale_quote_120m"]

assemble(pool, cfg, held):                          # stage 2 v2
    # pool: core legs, fresh quotes, safest rung per ladder, one leg per unit, ranked
    for leg in pool:
        copies = cfg.C
        if cfg.unit_cap is not None:
            room   = cfg.unit_cap - held.get(leg.ukey, 0)
            copies = min(cfg.C, floor(room / cfg.stake + 1e-6))
        if copies <= 0:
            capped.append(leg.ukey)                 # switch player: nothing else from this unit
            continue
        ok = [t for t in tickets
              if leg.game not in t.games
              and t.exp_miss + (1 - leg.p) <= cfg.B + 1e-6
              and len(t.legs) < cfg.L]
        for t in sorted(ok, key=(t.exp_miss, t.index))[:copies]:
            t.add(leg)

audit(ticket):                                      # stage 4 v2
    hard += ["live_leg_unmodeled"] if any leg has tip <= tb
    warn += ["miss_budget_exceeded"] if exp_miss > 0.69 + 1e-6
    warn += ["stale_quote_legs"] if any leg has age_min > 120
```

### 5.3 What was executed

- **Executed (jq, inline):** stages 0a, 0b, 1, 2, 4 and 4b, every summary in section 7, and the unit fixture in section 6.
- **Saved stage files checked against the runs.** A saved `.jq` file cannot be run from disk in this runner (`jq -f` is refused), so each body was pasted inline. After saving, a helper process pasted each of the five stage files once more and compared the output byte for byte (`cmp`) with the stored output: stage 0 against `asof_quotes.jsonl`, stage 1 against `asof_legs.jsonl`, stage 2 against `shadow_tickets_asof.jsonl` (and, with the config list swapped, against `shadow_tickets_exposure.jsonl` and the switch-player fixture), stage 4 against `shadow_audit_v2.jsonl`, stage 4b against `exposure_real.jsonl`. All identical. The `bt_*.jq` summaries were saved from the executed text and not re-run from the saved copy.
- **Not executed:** `cla298_booster_engine_v2.py` and `tests/test_cla298_booster_engine_v2.py`. Python was refused in this session. A helper process wrote the port from the executed jq programs. I read its `asof_select`, `rescore`, `pool`, `assemble`, `ticket_row`, `exposure_ledger` and `audit_ticket` against the jq, including the threshold constants, and found no difference; that is an inspection, not a test. Until someone runs `python3 cla298_booster_engine_v2.py --selftest` and `python3 -m unittest tests/test_cla298_booster_engine_v2.py -v` from the scripts folder, the jq stages are the only working implementation.

## 6. Unit-test examples

**Switch player, never a tighter rung** (`tests/fixture_switch_player_in.jsonl`, executed). Seven legs on four games, two tickets, $5 stake, budget 0.69, copy cap 1. Player AAA1 has a 30+ points NO at 95c/94c (the safest rung), a 25+ points NO at 91c/90c (tighter) and a 12+ rebounds NO at 93c/92c. Real tickets already hold $10 on AAA1.

| Config | `unit_cap` | Ticket 0 | Ticket 1 | `capped_units_skipped` |
|---|---:|---|---|---:|
| U0 | none | DDD4 AST 10, CCC3 PTS 25, **AAA1 PTS 30** | EEE5 REB 12, BBB2 PTS 30 | 0 |
| U1 | $10 | DDD4 AST 10, CCC3 PTS 25 | EEE5 REB 12, BBB2 PTS 30 | 1 |
| U2 | $15 | DDD4 AST 10, CCC3 PTS 25, **AAA1 PTS 30** | EEE5 REB 12, BBB2 PTS 30 | 0 |

- U1: room is $10 − $10 = $0, so AAA1 is skipped. Neither his 25+ rung nor his rebounds leg appears; the tickets are filled by other players.
- U2: room is $5, one copy. Only the safest rung is ever offered.
- U0 also shows the same-game rule: AAA1 would go to the less loaded ticket 1, but EEE5 from the same game is already there, so he goes to ticket 0.
- Checks on U0 ticket 0: expected misses 0.085 + 0.075 + 0.055 = 0.215; P(clean) 0.915 × 0.925 × 0.945 = 0.7998; posted multiple 1 ÷ (0.92 × 0.93 × 0.95) = 1.2303; $5 pays $6.15.

**As-of selection** (`tests/fixture_asof_in.jsonl`, 10 hand-made quotes, executed). One slate with games tipping at 4:00 PM and 7:00 PM, so the build time is 3:30 PM at a 30-minute lead and 1:00 PM at 180 minutes.

| Leg | Quotes logged | 30-minute lead uses | 180-minute lead uses |
|---|---|---|---|
| Player one, 25+ points NO | 12:30 PM 92c/91c; 2:45 PM 93c/92c; 3:45 PM 95c/94c | 2:45 PM quote, `age_min` 45 | 12:30 PM quote, `age_min` 30 |
| Player two, 12+ rebounds NO | 12:50 PM; 3:10 PM; 6:30 PM | 3:10 PM quote, `age_min` 20 | 12:50 PM quote, `age_min` 10 |
| Player three, 10+ assists NO | 3:40 PM only | absent (first quoted after the build) | absent |
| Player four, 5+ threes NO | 9:00 AM only | 9:00 AM quote, `age_min` 390 | 9:00 AM quote, `age_min` 240 |
| Player five, `*PROT` 10+ points YES | 1:30 PM 88c, no bid; 3:30 PM 89c/87c | 3:30 PM quote, `age_min` 0 | absent |

Four rows come out at the 30-minute lead and three at 180 minutes. The 3:45 PM and 6:30 PM quotes are never used.

**Re-score** (`tests/fixture_rescore_in.jsonl`, real rows from Dec 16, executed). A 20+ points NO at 90c/89c, quoted 17 minutes before the build, is core at 0.895; the same leg at the 180-minute lead (89c/88c) is filler. A 30+ points NO at 91c/90c whose quote is 142 minutes old is core and carries `stale_quote_120m`. A standard YES prop is `out` with `yes_prop_needs_prot`; a 98c NO is `watch`; a standard YES prop quoted 83c/77c is `out` with both `yes_prop_needs_prot` and `wide_quote`.

**Audit** (`tests/fixture_audit_in.jsonl`, executed):

| Ticket | Verdict | Why |
|---|---|---|
| Engine ticket `2026-12-04-A1S-L30-3` (4 legs, 0.28 expected misses) | PASS | |
| The same ticket with one leg's tip moved before the build time | BLOCK | `live_leg_unmodeled` |
| Engine ticket `2026-12-26-A1S-L30-6` (10 legs, raw expected misses 0.6900000000000001) | PASS | Inside the 0.000001 tolerance |
| Engine ticket `2026-12-11-A1-L30-0` | WARN | `stale_quote_legs` |
| Real ticket `S2026JA5MVF4SDIZGPESG` (8 legs, 1.12 expected misses) | WARN | Miss budget, two legs from one game, `*PROT` floor below 96c |
| Real ticket `S2026KMZ2JKG2G3275DN4` | BLOCK | `ncaab_on_kalshi` |

**Exposure rows** (`tests/fixture_exposure_in.jsonl`, three real $1.50 tickets from Dec 25, executed). A player held on all three gives `dollars: 4.5, tickets: 3`; a player on one gives `dollars: 1.5, tickets: 1`. One player held on all three had a missed leg (`missed: 1`), so the whole $4.50 rode on that miss.

## 7. Backtests

### 7.1 Leg calibration at the build quote

Graded NBA and NHL prop NO legs, Dec 3–26, 30-minute lead.

| Tier | Legs | Slates | Hit | `p_engine` | Hit − p (SE) | Brier, engine | Brier, ask |
|---|---:|---:|---:|---:|---:|---:|---:|
| Core (90–97c) | 3,455 | 19 | 92.88% | 92.15% | +0.73 (0.48) | 0.0660 | 0.0659 |
| Filler (80–89c) | 4,117 | 19 | 84.16% | 84.09% | +0.07 (0.52) | 0.1322 | 0.1323 |
| Watch (98c) | 207 | 17 | 95.65% | 96.79% | −1.14 (1.13) | 0.0418 | 0.0421 |

Core tier by sport: NBA 2,791 legs, 92.98% against 92.32% (+0.66, SE 0.47). NHL 664 legs, 92.47% against 91.42% (+1.05, SE 1.30).

Core tier with a quote 120 minutes old or less, by fold:

| Fold | Legs | Slates | Hit | `p_engine` | Hit − p (SE) |
|---|---:|---:|---:|---:|---:|
| F1 Dec 3–10 | 942 | 8 | 92.04% | 92.06% | −0.02 (0.56) |
| F2 Dec 11–18 | 1,067 | 6 | 93.53% | 92.13% | +1.40 (1.13) |
| F3 Dec 19–25 | 635 | 4 | 93.07% | 92.43% | +0.64 (1.02) |
| F4 Dec 26 | 240 | 1 | 95.00% | 92.06% | +2.94 (one slate) |

By ask band (same legs): 90–91c +1.10 (SE 0.83, 800 legs); 92–93c +1.78 (1.02, 808); 94–95c +0.79 (1.07, 738); 96–97c −0.59 (1.58, 538). After the pool rules (safest rung per ladder, one leg per unit) 1,760 legs remain: 93.24% against 92.76% (+0.48, SE 0.50), with no band or `kappa` group away from zero.

At a 180-minute lead: core 2,291 legs on 15 slates, 92.58% against 92.13% (+0.45, SE 0.56), Brier 0.0688 for both.

Reading: the mid at build time is as well calibrated as the mid at the last quote (CLA-269: +0.65, SE 0.47). The 98c hold-out is still short at build time, though by less (−1.1 against −2.4).

### 7.2 Quote age and time to own tip

| Split (core tier) | Legs | Hit − p (SE) |
|---|---:|---:|
| 30-minute lead, quote 120 minutes old or less | 2,884 | +0.90 (0.54) |
| 30-minute lead, older quote | 571 | −0.09 (0.86) |
| 180-minute lead, quote 120 minutes old or less | 1,732 | +0.04 (0.66) |
| 180-minute lead, older quote | 559 | +1.70 (1.07) |
| 30-minute lead, own tip under 2 hours away | 1,369 | +1.47 (0.83) |
| own tip 2 to 4 hours away | 521 | +0.07 (1.01) |
| own tip 4 to 8 hours away | 729 | −0.51 (1.43) |
| own tip 8 hours or more away | 265 (5 slates) | +3.42 (2.01) |

Reading: the old-quote effect changes sign between the two leads, so it is not a selection rule. A quote more than two hours old means the tracker stopped logging the leg, which a live builder would see as a failed requote. `stale_quote_120m` is therefore a monitor, and the replay's default pool drops such legs only so that every replayed ticket is priced from a quote the builder could have seen recently. Legs quoted 4 to 8 hours before their own tip are not measurably worse (−0.5, SE 1.4).

### 7.3 What happens between the build and the last quote

On the 3,455 core legs (30-minute lead): Brier 0.0660 at the build quote and 0.0660 at the last quote; mean probability 92.15% and 92.18%; mean absolute move 0.5c. At a 180-minute lead the mean move is 0.75c and the two Brier scores are again equal (0.0688).

| Where the leg sat at its last quote | Legs | Hit | Build probability | Ask at build → last |
|---|---:|---:|---:|---|
| Still core | 3,190 | 93.01% | 92.21% | 93.2c → 93.2c |
| Fell to filler | 157 | 90.45% | 89.19% | 90.5c → 88.0c |
| Rose to 98c (watch) | 72 | 93.06% | 95.66% | 96.5c → 98.0c |
| Out (wide or above 98c) | 36 | 91.67% | 92.51% | 93.9c → 97.0c |

Legs that moved 3c or more: 34 fell and hit 94.1%; 10 rose and 6 hit. At a 180-minute lead 36 fell (86.1%) and 17 rose (88.2%). Samples this small settle nothing.

Reading: 92% of build-time core legs are still core at tip, and the ones whose price fell did not hit less often than their build price implied. A requote guard that drops a leg because its ask slipped below 90c would not have helped. The 72 legs that rose to 98c repeat the watch-tier result: they hit 93%, not 96–98%.

### 7.4 Ticket replay at one build time

Eight tickets per slate at $5, built from graded legs. "Clean" means every leg hit. Dispersion is the slate-level variance of (clean − predicted) over the variance independent tickets would have.

30-minute lead, 17 slates:

| Config | Rank | Budget | Quote age rule | Tickets | Legs per ticket | Expected misses | Actual misses (SE) | P(clean) | Clean | SE | Dispersion | Posted multiple |
|---|---|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| **A1S (default)** | kappa | 0.69 | 120 min | 128 | 7.3 | 0.562 | 0.484 (0.062) | 56.2% | 74 (57.8%) | 4.5 | 1.03 | 1.71x |
| A1 | kappa | 0.69 | none | 136 | 7.5 | 0.584 | 0.500 (0.069) | 54.9% | 83 (61.0%) | 4.6 | 1.15 | 1.75x |
| A2S | p | 0.69 | 120 min | 127 | 8.6 | 0.530 | 0.567 (0.071) | 58.5% | 68 (53.5%) | 5.5 | 1.54 | 1.59x |
| A5S | kappa | 0.357 | 120 min | 125 | 4.4 | 0.335 | 0.240 (0.046) | 70.5% | 96 (76.8%) | 4.3 | 1.05 | 1.38x |

| Config | Ticket Brier, engine | Ticket Brier, product of asks | At most one miss (predicted) | Staked | Returned, posted | Returned, estimated RFQ |
|---|---:|---:|---:|---:|---:|---:|
| A1S | 0.231 | 0.232 | 121 (89.4%) | $640 | $614.73 | $605.23 |
| A1 | 0.236 | 0.234 | 123 (88.7%) | $680 | $715.75 | $703.94 |
| A2S | 0.222 | 0.236 | 118 (90.3%) | $635 | $518.41 | $511.76 |
| A5S | 0.182 | 0.180 | 124 (96.2%) | $625 | $661.51 | $655.18 |

180-minute lead (11 or 12 slates): A1S 48 of 88 clean against 56.2% predicted (SE 4.1); A1 56 of 96 against 54.7% (SE 4.7); A2S 51 of 88 against 58.5%, with 0.648 misses against 0.531 expected (SE 0.082); A5S 63 of 87 against 70.3% (SE 6.2).

Against CLA-269's last-quote replay on the same 17 slates:

| Replay | Tickets | Clean | Sum of P(clean) | Misses | Expected misses | Returned, posted |
|---|---:|---:|---:|---:|---:|---:|
| CLA-269 K1 (each leg at its own last quote) | 136 | 79 | 74.5 | 73 | 79.8 | $681.00 |
| A1 (one build time, no age rule) | 136 | 83 | 74.7 | 68 | 79.4 | $715.75 |
| A1S (one build time, fresh quotes) | 128 | 74 | 72.0 | 62 | 71.9 | $614.73 |

662 of A1's 1,024 ticket-legs (65%) also sit on a K1 ticket.

A1S by fold:

| Fold | Slates | Tickets | Expected misses | Actual misses | P(clean) | Clean | Staked | Returned, posted |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| F1 Dec 3–10 | 7 | 52 | 0.552 | 0.596 | 56.6% | 25 (48.1%) | $260 | $205.33 |
| F2 Dec 11–18 | 6 | 44 | 0.549 | 0.386 | 57.1% | 28 (63.6%) | $220 | $230.71 |
| F3 Dec 19–25 | 3 | 24 | 0.568 | 0.333 | 56.2% | 18 (75.0%) | $120 | $150.53 |
| F4 Dec 26 | 1 | 8 | 0.678 | 0.750 | 49.4% | 3 (37.5%) | $40 | $28.16 |

A1S misses per ticket: none on 74, one on 47, two on 6, three on 1. Tickets held 4 to 10 legs at 1.23x to 1.93x. The mean ticket-leg was quoted 3.1 hours before its own tip; 28% were more than 4 hours ahead and the longest was 11 hours.

Reading:

- Predicted and realised clean rates agree within 1.5 standard errors for every configuration at both leads. The miss budget works as a control when all legs are priced at one time.
- The engine does not need late quotes. A1 and A1S bracket CLA-269's K1 (83 and 74 clean against 79), and none of the three differs from its prediction.
- Slate-level dispersion is lower than CLA-269 measured (1.03 to 1.15 against 1.84), and no slate had zero clean tickets under `kappa` ranking. Seventeen slates is too few to call that a real difference.
- Probability ranking (A2S) is the weakest: 53.5% clean against 58.5% predicted at the 30-minute lead, more misses than expected at both leads, one slate with no clean ticket, and a lower multiple. It selects the 96–97c legs, the one band that ran below its mid in 7.1. `kappa` ranking stays the default for NO ceilings.
- Multiple per unit of risk (ln multiple ÷ −ln P(clean)): A1S 0.93, A2S 0.86.
- Money: P(clean) × posted multiple is about 0.96 for A1S, so the expected cost is about 4% of stake at posted prices and about 6% at the estimated RFQ multiple. The realised $614.73 on $640 (96.1%) is in line. Folds swing from 38% to 75% clean; do not read one fold.

### 7.5 Is the engine an edge?

No. Its ticket probability is no sharper than the product of asks (Brier 0.231 against 0.232), and its expected return is below 100% of stake. What it does is keep the cost of a ticket near 4% and make the clean rate predictable. The 277 real tickets of the same period returned $149.01 on $661.14 staked. Profit has to come from legs that beat their ask; section 7.8 holds the one candidate this brief found.

### 7.6 Exposure: what the real tickets held, and the capped build

`exposure_real.jsonl` has 2,521 unit rows on 21 slates, built from the 277 real tickets.

| Tickets holding the unit | Units | With a missed leg | Units, NCAAB removed | With a missed leg |
|---|---:|---:|---:|---:|
| 1 | 772 | 14.1% | 690 | 14.3% |
| 2–3 | 761 | 21.8% | 657 | 22.1% |
| 4–7 | 685 | 30.8% | 591 | 31.0% |
| 8 or more | 303 | 37.0% | 271 | 38.7% |

A unit held on many tickets often carries several different rungs, so part of this rise is mechanical. It is still the wrong direction: the units trusted most missed most. CLA-210 measured the same thing leg by leg (legs on 8–15 tickets hit 73.5% at an 84.2c ask).

Dollars riding on one unit: above $5 on 1,110 units, above $10 on 518, above $25 on 150. The most-held unit per slate sat on 1 to 30 tickets (median 7).

The single worst unit per slate, on the 16 slates with four or more tickets:

| Slate | Tickets | Staked | Worst unit | Held on | Missed on | Stake on those tickets | Share of slate stake |
|---|---:|---:|---|---:|---:|---:|---:|
| Dec 11 | 18 | $18.78 | a game total | 15 | 15 | $15.63 | 83% |
| Dec 17 | 19 | $62.99 | ATL–DEN margin | 8 | 8 | $45.13 | 72% |
| Dec 4 | 7 | $7.26 | a game total | 5 | 5 | $5.18 | 71% |
| Dec 20 | 9 | $32.68 | DET, J. Goff | 5 | 5 | $22.80 | 70% |
| Dec 16 | 19 | $58.17 | LAL, A. Reaves | 14 | 12 | $38.43 | 66% |
| Dec 22 | 8 | $12.20 | GSW, Y. Lendeborg | 7 | 3 | $7.38 | 60% |
| Dec 21 | 31 | $47.70 | LAC, B. Ingram | 17 | 16 | $26.06 | 55% |
| Dec 10 | 6 | $10.99 | GSW, G. Santos | 4 | 3 | $5.67 | 52% |
| Dec 12 | 6 | $6.12 | NYK, J. Hart | 5 | 3 | $3.07 | 50% |
| Dec 18 | 6 | $5.95 | PHX, D. Brooks | 3 | 3 | $2.96 | 50% |
| Dec 25 | 25 | $86.11 | OKC, B. Stirtz | 13 | 13 | $41.79 | 49% |
| Dec 26 | 38 | $203.65 | LAC, B. Ingram | 30 | 18 | $92.84 | 46% |
| Dec 3 | 30 | $31.46 | EDM, C. McDavid | 13 | 13 | $13.59 | 43% |
| Dec 8 | 16 | $21.68 | SJ, M. Celebrini | 7 | 4 | $8.11 | 37% |
| Dec 23 | 29 | $37.79 | DEN–LAL margin | 12 | 7 | $11.43 | 30% |
| Dec 15 | 5 | $9.82 | WSH, A. Protas | 1 | 1 | $1.64 | 17% |

On 10 of these 16 slates one unit missed on tickets carrying at least half the slate's stake. Over all 21 slates the figure is $349.50 of $661.14. Those tickets may have lost on other legs too; the table shows how much was riding on one outcome, not how much that outcome alone cost. On Dec 26, $163.87 of the $203.65 staked rode on one player, and three of the four most-held units came from one game (MEM–LAC).

Engine build with the real holdings as `held`, default A1S settings:

| Config | `unit_cap` | Slates | Tickets | Legs per ticket | Expected misses | Actual misses | P(clean) | Clean | SE | Staked | Returned, posted | Units skipped as capped |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| AX10 | $10 | 15 | 116 | 6.8 | 0.519 | 0.509 | 58.8% | 66 (56.9%) | 5.0 | $580 | $516.65 | 449 (up to 101 on one slate) |
| AX5 | $5 | 12 | 83 | 6.4 | 0.502 | 0.506 | 60.0% | 47 (56.6%) | 5.9 | $415 | $358.30 | 469 (up to 107) |

Reading: with the units the real tickets already held taken away, the engine still found enough other players to build calibrated tickets on 15 of 17 slates at a $10 cap. A $5 cap (nothing already held may be reused) lost five slates. The $10 figure is a proposal, not a fitted value.

### 7.7 Audit v2

| Tickets | BLOCK | WARN | PASS | Notes |
|---|---:|---:|---:|---|
| 277 real tickets | 190 | 87 | 0 | Same verdicts and reason counts as CLA-269 |
| A1S, 30-minute lead | 0 | 0 | 128 | One ticket at 0.6900000000000001 passes through the tolerance |
| A2S, 30-minute lead | 0 | 0 | 127 | Two such tickets |
| A5S, 30-minute lead | 0 | 0 | 125 | |
| A1, 30-minute lead | 0 | 85 | 51 | `stale_quote_legs` on 85 |
| A1S / A2S / A5S, 180-minute lead | 0 | 0 | 88 / 88 / 87 | |
| Dec 27 shadow tickets (4 sets) | 0 | 0 | 32 | Ungraded |

Seven engine tickets across the configurations sat a rounding error above 0.69 and would have been stamped `miss_budget_exceeded` by the CLA-269 audit. No engine ticket carries a hard block.

### 7.8 Team tails with real asks, outside NCAAB

The real tickets hold 647 team-tail ticket-legs outside NCAAB: 379 unique legs on 11 dates (Dec 8–26), each counted once at its earliest placement. Only the ask is known, so the engine probability is ask − 1c.

| Tier | Legs | Slates | Hit | Mean ask | Hit − ask | Brier, ask |
|---|---:|---:|---:|---:|---:|---:|
| Core (90–97c) | 95 | 9 | 89 (93.7%) | 92.3c | +1.4 | 0.0595 |
| Filler (80–89c) | 253 | 10 | 213 (84.2%) | 84.7c | −0.5 | 0.1312 |
| Below 80c (out) | 31 | 4 | 24 (77.4%) | 72.0c | +5.4 | 0.1674 |

Core by sport: NBA 49 of 53 (92.1c), NHL 33 of 35 (92.9c), NFL 6 of 6, NCAAF 1 of 1. Against the engine probability the core tier ran +2.4 points (SE 3.1).

By class, core and filler together (353 legs; here each leg is counted at its earliest in-band placement, which adds five legs first placed below 80c):

| Class | Legs | Slates | Hit | Mean ask | Hit − ask (SE) | z | Slates above ask |
|---|---:|---:|---:|---:|---:|---:|---:|
| Tail-total NO (game or team total stays under a high line) | 129 | 9 | 121 (93.8%) | 87.2c | +6.6 (3.5) | 1.9 | 7 of 9 |
| Alt-spread NO (team does not win by more than the line) | 135 | 11 | 110 (81.5%) | 86.3c | −4.8 (5.8) | −0.8 | 7 of 11 |
| Total floor YES (total clears a low line) | 89 | 9 | 76 (85.4%) | 86.7c | −1.3 (4.6) | −0.3 | 6 of 9 |
| All team tails | 353 | 11 | 307 (87.0%) | 86.7c | +0.3 (2.5) | 0.1 | 8 of 11 |

| Split | Legs | Hit | Mean ask |
|---|---:|---:|---:|
| Tail-total NO, NBA | 85 | 79 (92.9%) | 86.5c |
| Tail-total NO, NHL | 36 | 34 (94.4%) | 88.7c |
| Tail-total NO, NFL | 7 | 7 | 86.7c |
| Tail-total NO, before Dec 21 | 43 | 39 (90.7%) | 88.7c |
| Tail-total NO, Dec 21–26 | 86 | 82 (95.3%) | 86.4c |
| Alt-spread NO, NBA | 92 | 76 (82.6%) | 86.0c |
| Alt-spread NO, NHL | 34 | 27 (79.4%) | 87.2c |
| Alt-spread NO, before Dec 21 | 32 | 31 (96.9%) | 87.1c |
| Alt-spread NO, Dec 21–26 | 103 | 79 (76.7%) | 86.0c |

For comparison, the other modules on the same real tickets: prop NO ceilings, 2,070 unique legs, 89.8% against an 89.2c ask (+0.5, SE 0.6), and in the core band 1,055 legs at 92.5% against 92.5c. `*PROT` YES floors at 80c or more, 733 legs on 6 slates, 84.4% against 89.4c (−5.0, SE 2.9), below the ask on 5 of 6 slates. That is the same size as CLA-269's 6c haircut.

Reading:

- Taken together, placed team tails outside NCAAB were priced about right. Module M1 is not obviously broken there, which CLA-269 could not say.
- Tail-total NO is the only class in this brief that beat its ask by more than its standard error, in NBA and NHL alike. It is one of about 37 team-tail cells read here, the sample was chosen by the production booster builder (so it tests that builder's picks, not the class), and z = 1.9 is well short of the 3.0 bar. It earns a forward test, nothing more.
- Alt-spread NO ran below its ask, and badly so in the last six slates (79 of 103). The early slates went the other way (31 of 32), so this is noise until shown otherwise, but it is a reason not to count these legs as boosters yet.
- Placement times were not checked against tip times. Some Dec 26 tickets carry `LIVE` tags, so a few asks may be in-play prices.
- CLA-269's rule 6 asks for 150 core legs with 40 or more in each of NBA and NHL. This backward sample has 95 (53 and 35), and it is not a forward sample.

### 7.9 Dabble: the per-event cap

Same selector as CLA-269 (probability order, one leg per player), with the cap on legs per event varied. 39 slates.

| Cap per event | Slips built | Legs hit | Predicted | Slips at 13+ hits (predicted) | Slips at 9 or fewer | Dispersion of hits |
|---:|---:|---:|---:|---:|---:|---:|
| 1 | 5 | 57 of 80 (71.3%) | 50.3 | 2 (0.5) | 0 | 1.12 |
| 2 | 17 | 194 of 272 (71.3%) | 184.7 | 9 (4.2) | 3 | 2.16 |
| 3 | 25 | 276 of 400 (69.0%) | 269.2 | 11 (5.9) | 6 | 1.90 |
| **4 (kept)** | 30 | 331 of 480 (69.0%) | 322.1 | 12 (6.9) | 7 | 1.52 |
| 6 | 31 | 343 of 496 (69.2%) | 331.7 | 13 (7.0) | 7 | 1.57 |
| none | 31 | 343 of 496 (69.2%) | 331.7 | 13 (7.0) | 7 | 1.56 |

Reading: a cap of 4 changes one slate out of 31 and nothing else. Tighter caps block slates (a slip needs 16 legs from at most 16 ÷ cap events) without a better hit rate on the slips that remain; the 71.3% at caps 1 and 2 comes from 5 and 17 slates and is within noise of 69%. The cap stays at 4 as a guard against a one-game slip. Slip hits are more spread out than independent legs would be at every cap (dispersion about 1.5), so `p_13plus` remains a low estimate, as CLA-269 said. All Dabble candidates are NBA, NHL or NFL.

### 7.10 Dec 27 shadow tickets (ungraded)

Built at about 2:15 PM PT from quotes logged at or before the build time. This is after the build time and after the first tips, so it is not a pre-registered forecast in the way CLA-269's morning seed was. No Dec 27 result was read; the file holds no graded leg.

| Set | Build time | Tickets | Legs | Sum expected misses | Sum P(clean) | Sum P(at most one miss) | Mean multiple | $5 pays if clean |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| `LIVE2_K1`, 30-minute lead | 11:30 AM PT | 8 | 66 (63 NBA, 3 NHL; 14 games) | 5.35 | 3.98 | 6.89 | 1.90x | $9.43 to $9.65 |
| `LIVE2_K5`, 30-minute lead | 11:30 AM PT | 8 | 32 | 2.79 | 5.55 | 7.68 | 1.41x | $6.99 to $7.06 |
| `LIVE2_K1`, 180-minute lead | 9:00 AM PT | 8 | 62 | 5.37 | 3.96 | 6.88 | 1.91x | $9.45 to $9.65 |
| `LIVE2_K5`, 180-minute lead | 9:00 AM PT | 8 | 32 | 2.79 | 5.55 | 7.68 | 1.41x | $6.99 to $7.06 |

`LIVE2_K1` at the 30-minute lead expects 60.7 hits on 66 legs (SD 2.2) and 4.0 clean tickets of 8. Thirty of its 66 legs are also in CLA-269's morning seed; on those the ask moved 0.5c on average. When the owner opens Dec 27, fewer than 56 leg hits or fewer than 2 clean tickets counts against the engine. One slate settles nothing.

## 8. Shadow-output schemas and consumers

Proposed home once adopted: `research/claude_architect/shadow/booster_engine_v2/` (new; nothing reads it today). All files are JSON Lines. Fields not listed are as in CLA-269 section 8.

### 8.1 As-of quote row (`asof_quotes.jsonl`; marker field `asof: 1`)

| Field | Type | Meaning |
|---|---|---|
| `lead` | integer | Minutes between build time and first tip |
| `tk`, `sd`, `sp` | string | Ticker, side, sport |
| `d` | string | Slate date (PT) |
| `a`, `b` | number or null | Ask and bid of the as-of quote |
| `t`, `tip` | string | Quote time and tip time, with offset |
| `tb` | string | Build time as a PT clock string without offset |
| `age_min`, `own_lead_min` | integer | Section 4.1 |

### 8.2 `cla298.booster_engine.leg.v2` — parlay builder, pre-bet audit

The v1 fields, computed from the as-of quote, plus `lead`, `t`, `tip`, `tb`, `age_min`, `own_lead_min`, and the comparison fields `a_last`, `b_last`, `p_last`, `tier_last` (replay only; absent in live use). New `block` value `live_leg_unmodeled`; new `monitors` value `stale_quote_120m`.

### 8.3 `cla298.booster_engine.ticket.v2` — parlay builder

The v1 fields plus:

| Field | Type | Meaning |
|---|---|---|
| `lead`, `tb` | integer, string | The one build time every leg was priced at |
| `checks.one_build_time` | boolean | Always true for engine tickets |
| `checks.no_live_leg` | boolean | Every leg tips after `tb` |
| `checks.max_age_min` | integer or null | Quote-age rule used |
| `checks.unit_cap_dollars` | number or null | Dollar cap per unit used |
| `capped_units_skipped` | integer | Units the slate's build skipped because the cap was reached |
| `legs[]` | array | Adds `cls`, `game`, `ukey`, `ladder`, `tier`, `age_min`, `tip`, so the audit can read a ticket row directly |

### 8.4 Exposure row (`exposure_real.jsonl`; marker field `exposure: 1`) — parlay builder, pre-bet audit, post-mortem

`d`, `ukey`, `sport`, `dollars` (summed stake of tickets holding the unit), `tickets`, `missed` (0, 1 or null before grading).

### 8.5 `cla298.booster_engine.audit.v2` — pre-bet audit and post-mortem

The v1 fields plus `src` (`ledger` or `engine`), `cfg`, `exp_miss_raw` (unrounded), and `counts.live`, `counts.stale`.

### 8.6 Dabble

`cla269.booster_engine.dabble16.v1`, unchanged.

### 8.7 How each consumer reads it

- **Parlay builder:** fix one build time per wave. Requote every pool leg at that time and run stage 1 v2 and stage 2 v2, passing the exposure rows for tickets already held on the slate. Take the ticket rows, or take leg rows with `tier: "core"` and `kalshi_ok: true` and apply its own assembly while honouring `unit_cap`. A second wave later in the day is a new build with the first wave's tickets in `held`.
- **Pre-bet audit:** before each wave, write the exposure rows for held plus proposed tickets and one audit row per proposed ticket. Show the three units with the most dollars riding beside the verdicts.
- **Dabble builder:** read the `dabble16` row as before. If `built` is false, widen the candidate list; never send another length.
- **Post-mortem:** fill `missed` on the exposure rows and report, per slate, the share of stake that sat on tickets where the worst unit missed (the table in 7.6).

## 9. Promotion criteria

Counted on slates the owner has opened, dated Dec 27 or later. All counters stand at zero. A rule that claims a leg beats its price needs a forward slate-clustered t-statistic of 3.0 or more, an entry in the multiple-testing ledger, a paper test on single contracts, and the owner's yes. Rules 1, 4 and 5 are controls, not edge claims; they are checked for calibration and still need the owner's yes before any live use.

| # | Rule | Sample | Pass | Fail or fallback |
|---|---|---|---|---|
| 1 | Engine tickets at one build time (A1S). Replaces CLA-269 rule 1's quote convention | At least 12 slates and 96 shadow tickets | Clean ≥ ΣP(clean) − 1.645 × √(1.84 × Σp(1 − p)): 44 of 96 at a 56% average. Ticket-leg hit − `p_engine` ≥ −1.5 points on 700 or more legs. Ticket Brier within 0.005 of the product-of-asks Brier | Below ΣP(clean) − 2.33 SD (39 of 96): back to design |
| 2 | Tail-total NO beats its ask | Paper legs on single contracts: every tail-total NO at an 80–97c ask the production booster builder selects, NBA, NHL and NFL, ask logged at build time. At least 330 legs on 20 or more slates | t ≥ 3.0 on (hit − ask − fee), with the gap positive in NBA and in NHL separately. Fee per contract 0.07 × ask × (1 − ask), 0.8c at 87c, as the tracker computes it | Priced at the mid like any other M1 leg. At the gap seen here 330 legs would give t near 3; at half that gap about 1,300 are needed |
| 3 | Alt-spread NO as a booster class | 150 forward legs | Hit rate within 2 clustered SE of the mean ask | More than 2 SE below: class veto in M1. Until then, shadow only |
| 4 | Dollar cap per unit | 10 slates with exposure rows written before every wave | No unit above the cap on any engine ticket set; capped builds still meet rule 1 | Cap value is the owner's call ($10 proposed at $5 tickets) |
| 5 | Exposure warning in the pre-bet audit | 10 slates of placed tickets | An exposure table exists before every placement wave; post-mortem lists the share of stake on the worst unit | |
| 6 | Quote-age monitor | Live use | A leg the builder cannot requote within 120 minutes raises `stale_quote_120m` | Not a selection rule; no promotion test |
| 7 | CLA-269 rules 2 to 5 and 7 (copy cap, `*PROT` haircut, `*PROT` at 96c+, 98c hold-out, Dabble selector) | As written there | Unchanged | Unchanged |

Demotion: any promoted rule whose next 150 legs fall more than 2 clustered standard errors below `p_engine` returns to shadow.

Dollars: shadow costs $0. If rule 1 passes and the owner agrees, 8 tickets at $5 is $40 per slate, with an expected cost of about $1.60 to $2.30 per slate (4.1% at posted prices, 5.7% at the estimated RFQ multiple). No result here is a reason to raise the stake per ticket.

Multiple-testing count for this brief: 8 rules or versions tested and about 85 cells read (`ledger_entry_cla298.json`, a proposed entry; this worker did not append to the shared ledger). The best cell, tail-total NO at z = 1.9, does not survive a correction for the 37 team-tail cells.

## 10. Verdicts against the brief's priorities

| Priority | Verdict |
|---|---|
| Protected star floors | No new pre-Dec 27 data. Real placed `*PROT` YES legs at 80c+ ran 5.0 points under their ask (733 legs), matching CLA-269's 6c haircut. Rules 3 and 4 of CLA-269 stand. The v2 stages carry the same M6 pricing |
| Right-tail breakouts | NO ceilings priced at one build time are calibrated (+0.73 points, SE 0.48, 3,455 legs) and need no later requote. Legs that rise to 98c after the build hit 93%, repeating the 98c hold-out |
| Independent tail-total and spread boosters | First real-ask reading outside NCAAB: calibrated overall. Tail-total NO +6.6 points (z 1.9), a lead for a forward test. Alt-spread NO −4.8 points, kept out of the booster count |
| Dabble 16-leg accuracy | Per-event cap tested and found immaterial. Selector unchanged: exactly 16 or a block |
| Combo multiplier efficiency | `kappa` ranking gives 1.71x for a 56% clean chance against 1.59x for 58.5% under probability ranking, and stayed calibrated where probability ranking did not. Expected cost about 4% of stake |
| Pre-bet and post-mortem auditing | Audit tolerance fixed; live-leg block and stale-quote warning added; exposure table added. On 10 of 16 real slates one unit missed on tickets holding at least half the stake |

## 11. Not verified, and limits

- **Python not run.** The port and tests have never executed.
- **Forward results unopened.** Dec 27 and later are locked. Nothing in this report is a forward test.
- **Coverage.** The build-time replay tests NBA and NHL prop NO ceilings only. Team tails and `*PROT` floors have no build-time quotes in the tracker. NCAAB was left out of the replay.
- **Quote source.** The build quote is the tracker's logged ask and bid, not an executable RFQ price. The tracker logs a leg only in slots where its own filter passes, so an old quote means the leg left the tracker, not that the market stood still.
- **Build time.** Defined from the first non-NCAAB tip in the tracker. On four slates that put the build at 9:30 AM or earlier, well ahead of evening games; real waves may be placed later.
- **Small ticket sample.** 128 tickets on 17 slates; fold clean rates from 38% to 75%.
- **Thresholds** (90–97c, the 96c line, the 98c hold-out, 0.69 budget) were chosen in earlier briefs on overlapping data and were not re-fitted here. The 120-minute age rule and the $10 unit cap are proposals.
- **Team-tail sample.** Selected by the production builder, ask only, placement time not checked against tip, 9 to 11 slates per class. The tier table and the class table count five legs differently (earliest placement against earliest in-band placement).
- **Exposure rows.** `missed` is 1 if any leg on the unit missed on any ticket, so it rises mechanically with the number of tickets. Team-total units are keyed as the ledger extract stores them, which may merge both teams' totals in one game. Standing-rule and stake figures come from the ledger extract and were not checked against the exchange.
- **Dec 27 shadow tickets** were computed after their build time.
- **Dabble** evidence is unchanged from CLA-269: Oct 21–Dec 25, few slates with a real choice.

## 12. Files

| File | Rows | Content |
|---|---:|---|
| `stage0_asof_select.jq`, `stage1_rescore_v2.jq`, `stage2_build_v2.jq`, `stage4_audit_v2.jq`, `stage4b_exposure.jq` | | Stage programs as executed (one line each) |
| `bt_*.jq` | | Summary programs behind section 7 |
| `cla298_booster_engine_v2.py`, `tests/test_cla298_booster_engine_v2.py` | | Python port and unittest file. Not executed |
| `ft_slim.jsonl` | 103,384 | Non-NCAAB quote rows logged before their own tip |
| `asof_quotes.jsonl` | 32,496 | As-of quotes: 18,741 at the 30-minute lead (20 slates), 13,755 at 180 minutes (16 slates) |
| `asof_legs.jsonl`, `asof_legs_l30.jsonl` | 32,349, 18,607 | Stage-1 v2 leg rows; the 30-minute lead holds core 3,756, filler 4,519, watch 223, out 10,109 |
| `shadow_tickets_asof.jsonl` | 907 | Ticket rows: A1, A1S, A2S, A5S at both leads, plus 32 ungraded Dec 27 rows |
| `shadow_tickets_exposure.jsonl` | 199 | AX10 and AX5 ticket rows |
| `exposure_real.jsonl` | 2,521 | Exposure rows from the 277 real tickets |
| `shadow_audit_v2.jsonl` | 1,184 | Audit rows: 277 real tickets and 907 engine tickets |
| `tests/fixture_switch_player_in.jsonl`, `tests/fixture_switch_player_expected.jsonl` | 8, 6 | Switch-player fixture and executed output |
| `tests/fixture_asof_*`, `fixture_rescore_*`, `fixture_audit_*`, `fixture_exposure_*` | 10 → 7, 15 → 8, 14 → 6, 31 → 15 | Input and executed output rows for the as-of, re-score, audit and exposure fixtures |
| `ledger_entry_cla298.json` | | Proposed multiple-testing ledger entry (not appended) |
| `README.md` | | Commands, check values, verification results, traps |

To reproduce a stage, paste the body of its `.jq` file between single quotes after `jq -s -c`, with the inputs named in the README.
