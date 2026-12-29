# CLA-325 scripts: assists-leg cushion rules (potential assists, assist-to-pass)

Written 2026-12-27 (PT) by the packaging fork of Claude Architect Worker 4. Research and shadow
output only. Nothing here touches production code, a database, an order, an RFQ or a daemon.
No outcome of a game on or after 2026-12-27 was opened: the Dec 27 files hold pre-bet leg
fields only (tag, stake, leg count, ticker, side, ask, bid, rung, player).

## Class definition (`cushion_class`)

`m20` is the player's mean assists over his last 20 games before the slate (games on disk),
`n20` the number of games in that window.

| Order | Condition | Class |
|---|---|---|
| 1 | side is `no` | `NO_CEILING` |
| 2 | no feature row, `m20` missing, or `n20 < 8` | `UNVERIFIED` |
| 3 | rung 2: `m20 >= 5.0` | `CORE` |
| 3 | rung 2: `4.0 <= m20 < 5.0` | `THIN` |
| 3 | rung 2: `m20 < 4.0` | `BARE` |
| 4 | rung 4: `m20 >= 7.5` | `CORE` |
| 4 | rung 4: `6.0 <= m20 < 7.5` | `THIN` |
| 4 | rung 4: `m20 < 6.0` | `BARE` |
| 5 | rung 6: `m20 >= 9.0` | `THIN` (no CORE class exists at 6+) |
| 5 | rung 6: `m20 < 9.0` | `BARE` |
| 6 | rung 8 and above | `BARE` |

## What ran and what did not

- **Ran (jq, inline):** stage A on Dec 27 and Dec 26, stage B1 and B2 on Dec 27, all three
  stages on the fixture, and the main thread's analysis passes. Six analysis bodies were saved
  afterwards by the main thread in `analysis_programs.md`; the bodies of the remaining passes
  were run inline and not kept (that file lists which).
- **Did not run:** `pa_cushion_rules.py` and `test_pa_cushion_rules.py`. Python is refused in
  this runner. The port was desk-checked against the jq line by line; the jq outputs are the
  reference. `jq -f` is refused too, so a saved `.jq` body must be pasted inline to run it.

## Files

| File | Rows | What it is |
|---|---:|---|
| `d27_ast_legs.jsonl` | 202 | Assists leg-slots on the 28 tickets placed for Dec 27 (pre-bet fields) |
| `d27_tickets.jsonl` | 28 | `{tag, stake, n_legs}` for every Dec 27 ticket; stakes sum to $80.88 |
| `d27_tagged.jsonl` | 202 | Stage A output: leg-slots with `cls`, `m20`, `min20`, `n20`, `stale` |
| `shadow_rules_2026-12-27.jsonl` | 202 | Stage B1 output, schema `cla325.nba03.rules.v1` |
| `audit_2026-12-27.json` | 1 | Stage B2 output, schema `cla325.nba03.audit.v1`: 28 tickets, 44 player-sides, summary |
| `d26_ast_legs.jsonl` | 52 | Dec 26 placed assists legs with grades (from `CLA-236_scripts/fwd26_legs.jsonl`) |
| `d26_tagged.jsonl` | 52 | The same with class and as-of features |
| `stage_a_class_tag.jq` | 1 line | Stage A body as first run for Dec 27 (feature check before side check) |
| `stage_a_class_tag_d26.jq` | 1 line | Dec 26 variant as run (joins `state230_20261227.jsonl` by player id) |
| `stage_a_class_tag_fixed.jq` | 1 line | Stage A with the side check first; this is the definition above |
| `stage_b1_leg_rows.jq` | 1 line | Stage B1 body as run |
| `stage_b_ticket_audit.jq` | 1 line | Stage B2 body as run |
| `pa_cushion_rules.py` | about 330 lines | Python port, standard library only, **not executed** |
| `test_pa_cushion_rules.py` | 25 tests | unittest file, **not executed** |
| `analysis_programs.md` | 6 programs | Written afterwards by the main thread: verbatim bodies P1 to P6 (band by rung, panel floor table, class by price, weak-class contrast and walk-forward haircut, panel class table, corrected Dec 26 post-mortem). The other analysis bodies were not kept |
| `tests/fixture_features.jsonl` | 10 | Hand-built feature rows (one with null features, one with 5 games) |
| `tests/fixture_legs.jsonl` | 17 | Hand-built leg-slots over three tickets |
| `tests/fixture_tickets.jsonl` | 4 | Four tickets; the fourth holds no assists leg |
| `tests/expected_tagged.jsonl` | 17 | Fixed stage A on the fixture |
| `tests/expected_tagged_verbatim_order.jsonl` | 17 | First-run stage A on the fixture (differs on one leg) |
| `tests/expected_shadow_rules.jsonl` | 17 | Stage B1 on the fixture |
| `tests/expected_audit.json` | 1 | Stage B2 on the fixture |
| `tests/d27_tagged_fixed_order.jsonl` | 202 | Fixed stage A on the real Dec 27 inputs; byte-identical to `d27_tagged.jsonl` (`cmp`) |

## Leg, ticket and day tags

Leg tags (stage B1): `PA_NO_CEILING` (side no); `PA_NOT_PROT` (YES on a series without PROT);
`PA_PRICE_CUSHION_CONFLICT` (YES, ask 0.90+, class BARE or UNVERIFIED); `PA_MARKET_DISCOUNT`
(YES, class CORE, ask under 0.90); `PA_STALE_STATE` (team has 1+ games missing from the state);
`PA_LOW_MINUTES` (`min20 < 26`); `PA_WIDE_QUOTE` (width 5 cents or more, after rounding to four
decimals); `PA_UNDER_PROT_FLOOR_96` (YES, ask under 0.96).

Ticket tags (stage B2): `PA_E2_WEAK_CAP` (more than one BARE or UNVERIFIED YES leg);
`PA_V5_NESTED_RUNG` (a player and side twice on a ticket); `PA_V4_BAND` (a YES and a NO assists
leg on one player); `PA_E3_TEAM_CAP` (more than two assists legs from one team).

Day tag: `PA_E1_PLAYER_DAY_CAP` when a player-side's share of the day's tickets or dollars is
above 0.50 (CORE-only) or above 0.25 (any THIN, BARE, UNVERIFIED or NO_CEILING leg). Shares use
all tickets of the day as the denominator, including tickets with no assists leg.

Every row carries `action: "NONE"`, `promoted: false`, `leg_adjust_pp: 0`,
`max_stake_change_usd: 0`. `class_rate_ref` is a reference frequency from the player-game panel
(CORE rung 2 0.974, CORE rung 4 0.962, THIN rung 2 0.884, THIN rung 4 0.872, THIN rung 6 0.875),
not a leg probability. Stage B1 adds one field beyond the requested schema, `player_token`
(the third ticker token), used as the player key in stage B2.

## Dec 27 audit headline (pre-bet)

- 28 tickets, $80.88; 27 hold an assists leg; 202 leg-slots, 46 distinct legs.
- Slots by class: CORE 72, THIN 92, BARE 30, UNVERIFIED 0, NO_CEILING 8.
  Distinct legs: CORE 13, THIN 20, BARE 10, NO_CEILING 3.
- Leg-tag slots: NO_CEILING 8, NOT_PROT 0, PRICE_CUSHION_CONFLICT 21, MARKET_DISCOUNT 11,
  STALE_STATE 161, LOW_MINUTES 14, WIDE_QUOTE 45, UNDER_PROT_FLOOR_96 145.
- Ticket tags: E2_WEAK_CAP 6, E3_TEAM_CAP 4, V4_BAND 0, V5_NESTED_RUNG 0.
- Day cap: 7 of 44 player-sides. Lendeborg 17 tickets (60.7% of tickets, 62.3% of dollars, THIN);
  Hart 14 (50.0%, 50.6%, BARE); Holiday 14 (50.0%, 53.1%, THIN); Black 14 (50.0%, 50.4%, CORE,
  tagged on dollars); Edgecombe 11; Rollins 8; Acuff 8.

## Reproduce

Paste the body of the named file between single quotes.

```
cat research/claude_architect/reports/CLA-230_scripts/shadow_nba03_20261227.jsonl \
    research/claude_architect/reports/CLA-325_scripts/d27_ast_legs.jsonl \
  | jq -c -n '<stage_a_class_tag_fixed.jq>' > d27_tagged.jsonl
jq -c '<stage_b1_leg_rows.jq>' d27_tagged.jsonl > shadow_rules_2026-12-27.jsonl
cat shadow_rules_2026-12-27.jsonl d27_tickets.jsonl | jq -n '<stage_b_ticket_audit.jq>' > audit_2026-12-27.json
```

Fixture: the same three commands with `tests/fixture_features.jsonl`, `tests/fixture_legs.jsonl`
and `tests/fixture_tickets.jsonl`. With Python available:
`python3 -m unittest test_pa_cushion_rules -v`, then
`python3 pa_cushion_rules.py --legs d27_ast_legs.jsonl --features ../CLA-230_scripts/shadow_nba03_20261227.jsonl --tickets d27_tickets.jsonl --out out/`.

## Checks that ran

| Check | Result |
|---|---|
| Fixed stage A on real Dec 27 inputs against `d27_tagged.jsonl` | byte-identical |
| Name-key collisions in the Dec 27 shadow feed | 424 rows, 424 distinct keys, none |
| Each of the 46 distinct Dec 27 legs: joined feed row's Kalshi key ends the ticker token, and `m20` matches | 46 of 46 |
| Ticker team against feed team | consistent on all 20 teams (GSW/GS, NYK/NY, SAS/SA, WAS/WSH are the same clubs) |
| Fixture: every class, every leg tag, every ticket tag, both cap forms | covered; outputs match the hand-derived expectations |

A ticker-token join would be worse than the name join: 13 pairs of players in the feed share a
Kalshi key (for example Donovan and Davion Mitchell, Amen and Ausar Thompson, Jalen and Jaylin
Williams on one team).

## Defects found in the main thread's passes

1. **Check order in stage A.** The first-run tagger tests the feature row before the side, so a
   NO leg without features is `UNVERIFIED`, not `NO_CEILING`. Dec 27: no row changes. Dec 26:
   2 of 18 NO legs are affected (both hit). The fixed file and the port test the side first.
2. **Raw float width test.** `(.ask - .bid) < 0.05` passes some exact 5-cent quotes
   (0.94 - 0.89 is 0.04999999999999993) and rejects others. In `legs140.jsonl` 25 such rows were
   counted as tight and 26 were not. Effect: YES at 0.90+ unchanged (285 legs, 261 hits either
   way); YES at 0.85+ loses 1 leg (a hit); NO at 0.90+ loses 11 legs (10 hits), 590 to 579.
   On Dec 27 leg-slots the raw test disagrees with the rounded one on 18 rows. Stage B1 rounds
   the width to four decimals first.
3. **Dec 26 post-mortem dollars.** Three records (`D26LIVE_PROT_1000X`, `_100X_B`, `_500X`) use
   another layout (`cost_dollars`, no `tag`, no `stake`, no leg phase) and were counted at $0.
   Their costs are $4.90, $4.98 and $4.99. Day dollars are $184.75, not $169.88; dollars on the
   19 tickets lost to an assists leg are $93.75, not $78.88 (all three are among the 19).
   They are in-game tickets by name and belong outside any pre-game table.
4. **`dead_by_weak_only: 1` is a NO-ceiling miss.** That ticket (`D26W2_80_500X`) lost on a NO 8+
   leg. No Dec 26 ticket was lost to BARE or UNVERIFIED YES legs alone.
5. **Degenerate standard errors.** A contrast whose comparison group hit 100% (for example
   "k2 within ratio>=2", 18 legs; CORE at 0.85 to 0.90, 8 legs) reports an SE near zero.
6. **`cls_prod` in the Dec 27 per-ticket pass** applies class rates measured on legs priced
   0.90+ to legs priced 0.85 to 0.90 (PROT_A and PROT_B waves). Use it only for the waves with
   a 0.90 floor.
7. **Pooled placed-leg table counts tickers, not player-games.** "CORE under 0.90: 0 of 2" is
   one player-game (Boozer 2+) on the standard and the Protected series.
8. **Labels in the panel class pass:** `core2_n10` filters `n20 >= 15`; `bare4` covers m20 4.5 to
   6 only.

Not defects: no null `hit`, `ask` or `bid` in `legs140.jsonl`; no null quote and no
position-suffix player token among the Dec 27 legs; all 202 Dec 27 slots are on PROT series.

## Limits of the port

An empty day (no ticket or zero total stake) raises `ValueError`; the jq would fail on a null
total as well. Accent handling covers five characters only (ć, č, ö, ū, é), as in the jq; any
other accented letter is dropped from the key and the leg falls to `UNVERIFIED` if the feed
spells the name in ASCII.
