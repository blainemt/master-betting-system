# CLA-323 stage files: rebound leg rules (S1) and ticket lint (S2)

Written 2026-12-27 by the packaging fork. Research only. Nothing here places a bet, changes a stake or touches production code. No result for a game on or after 2026-12-27 was opened.

**What ran and what did not.** Every `.jq` body below ran inline as a single-quoted `jq -s -c` program (this runner refuses `jq -f` and Python). `leg_rules_nba01.py` and `test_leg_rules_nba01.py` have **never been executed**.

## Files

| File | Content |
|---|---|
| `s1_leg_rules.jq` | FINAL stage S1 as run on the real pool. `p_book` is the quote mid; `class_rate_is_gate_only: true` |
| `s2_ticket_lint.jq` | FINAL stage S2 as run on the Dec 27 receipts |
| `s1_leg_rules_fixed.jq`, `s2_ticket_lint_fixed.jq` | Same stages with the defects below repaired. Not what produced the report's numbers |
| `shadow_legrules_dec27_1157.jsonl` | S1 (final) on `data/prewarm_pool/pool_20261227T1157.json`: 114 rows (6 ANCHOR, 43 SUPPORT, 63 THIN, 2 NONE; 6 REVIEW, 108 VETO) |
| `d27_ticket_lint.json` | S2 (final) on the 28 Dec 27 receipts (written by the main thread) |
| `leg_rules_nba01.py` | Python port of the **fixed** stages. Never executed |
| `test_leg_rules_nba01.py` | 20 unittest cases against the fixed expected files. Never executed |
| `tests/fixture_shadow.jsonl` | 12 shadow rows: 11 real rows of `CLA-228_scripts/shadow_nba01_2026-12-27.jsonl` and 1 constructed row (`fixture-zero`, projected minutes 0) |
| `tests/fixture_pool.json` | 21 legs: 8 real pool legs and 13 constructed legs tagged `fixture_case` |
| `tests/fixture_tickets.json` | Two receipt-layout tickets back to back (a JSON stream, like `cat a.json b.json`): `FIX_BREAKS_ALL`, `FIX_CLEAN_ANCHORS` |
| `tests/fixture_tickets_edge.json` | One ticket, `FIX_EDGE`, that crashes the final S2 (see D5). Used only with the fixed stage |
| `tests/expected_s1.jsonl` | Final S1 on the fixtures: 19 rows |
| `tests/expected_s1_fixed.jsonl` | Fixed S1 on the fixtures: 20 rows |
| `tests/expected_s2.json` | Final S2 on `fixture_tickets.json` |
| `tests/expected_s2_fixed.json` | Fixed S2 on `fixture_tickets.json` + `fixture_tickets_edge.json` |

## Commands

`R=/workspace/master-betting/research/claude_architect/reports`, `S=$R/CLA-323_scripts`. Paste the file body between the single quotes (the bodies hold no apostrophes).

```
# S1: shadow feed + one pool file -> one row per rebound leg
cat $R/CLA-228_scripts/shadow_nba01_2026-12-27.jsonl /workspace/master-betting/data/prewarm_pool/pool_20261227T1157.json | jq -s -c '<body of s1_leg_rules.jq>' > $S/shadow_legrules_dec27_1157.jsonl

# S2: shadow feed + receipt files -> ticket rows, wave exposure, lint counts
cat $R/CLA-228_scripts/shadow_nba01_2026-12-27.jsonl /workspace/master-betting/data/real_bets/2026-12-27_*.json | jq -s -c '<body of s2_ticket_lint.jq>' > $S/d27_ticket_lint.json

# Fixtures
cat $S/tests/fixture_shadow.jsonl $S/tests/fixture_pool.json | jq -s -c '<body of s1_leg_rules.jq>' > $S/tests/expected_s1.jsonl
cat $S/tests/fixture_shadow.jsonl $S/tests/fixture_tickets.json | jq -s -c '<body of s2_ticket_lint.jq>' > $S/tests/expected_s2.json
cat $S/tests/fixture_shadow.jsonl $S/tests/fixture_pool.json | jq -s -c '<body of s1_leg_rules_fixed.jq>' > $S/tests/expected_s1_fixed.jsonl
cat $S/tests/fixture_shadow.jsonl $S/tests/fixture_tickets.json $S/tests/fixture_tickets_edge.json | jq -s -c '<body of s2_ticket_lint_fixed.jq>' > $S/tests/expected_s2_fixed.json

# Python (not yet run anywhere)
python3 -m unittest test_leg_rules_nba01 -v
python3 leg_rules_nba01.py --shadow SHADOW.jsonl --pool POOL.json --out rows.jsonl
python3 leg_rules_nba01.py --shadow SHADOW.jsonl --tickets RECEIPT1.json RECEIPT2.json --out lint.json
```

S1 dispatches on keys: rows with `schema_version` are shadow rows, the object with `legs` is the pool. S2 treats every object with `tag` as a ticket.

## Fixture cases (S1)

| Leg | Case | Final S1 | Fixed S1 |
|---|---|---|---|
| Boozer 2+, Hayes 2+, J. Smith 2+ (real) | anchor, stale history | ANCHOR, REVIEW | same |
| Wolf 2+ (real, 0.96 / 0.88) | wide quote | ANCHOR, REVIEW, `WIDE_QUOTE` | same |
| Suggs 2+ (real) | cushion 2.55 | SUPPORT, VETO `CUSHION_UNDER_3` | same |
| Clingan 6+, Jokic 6+ (real) | cushion 1.7 | THIN, VETO `THIN_CUSHION` | same |
| T. Harris 2+ (real) | under 8 games | NONE, VETO `HISTORY_LT_8` | same |
| Jokic NO 20+, NO 32+ | NO side | `CEIL_TIGHT` / `CEIL_3X`, VETO `NO_PLAYER_CEILING` | same |
| Boozer 2+ on `KXNBAREB` | YES off Protected | VETO `YES_NOT_PROT` | same |
| Hayes 4+ bid null; Hayes 6+ ask and bid null | empty book | VETO `EMPTY_BOOK`; `p_book` null | same |
| McDaniels 2+ Questionable | injury tag | VETO `INJURY_TAG` | same |
| Eason 2+ phase live | not pre-game | VETO `NOT_PREGAME` | same |
| `ORLJSUGGSPG-2` | position code in place of a jersey number | resolves to Suggs | same |
| `LALXNOBODY99-2` | no shadow row | VETO `NO_SHADOW_ROW` | same |
| `ORLJCAIN8-2` | projection 8.1 min against a 13.8 window | THIN, `MINUTES_BELOW_WINDOW` | same |
| `MEMCBOOZER27` (no rung) | ticker does not parse | **row missing** | VETO `TICKER_UNPARSED` |
| `INDZZERO1-2` | projected minutes 0 | **NONE, REVIEW, no veto** | VETO `NO_CUSHION` |
| Boozer points leg | other series | not emitted | not emitted |

## Fixture cases (S2)

| Ticket | Final S2 | Fixed S2 |
|---|---|---|
| `FIX_BREAKS_ALL` (9 rebound legs + 1 points leg) | all 8 lint codes; `stacked_players` 2 | all 8 codes; `stacked_players` 1 |
| `FIX_CLEAN_ANCHORS` (4 anchors + 2 points legs) | no lint; expected misses 0.068; class product 0.9337 | same |
| `FIX_EDGE` | **aborts** (D5) | 7 rebound legs, 1 unparsed, 1 ask missing, `dup_player` 1, `stacked_players` 0 |

## Defects found in the final stages

| # | Stage | Defect | Minimal input | Fixed variant |
|---|---|---|---|---|
| D1 | S1, S2 | A rebound leg whose ticker fails the capture is dropped with no row and no count | ticker `KXNBAREBPROT-26DEC27MEMLAL-MEMCBOOZER27` | S1 emits VETO `TICKER_UNPARSED`; S2 counts `unparsed` and adds `REB_TICKER_UNPARSED` |
| D2 | S1 | Features present but expected rebounds 0 gives class NONE with **no veto**, so the leg is REVIEW (INCLUDE once history is fresh) | shadow row with `prod_projected_minutes: 0` | veto `NO_CUSHION` |
| D3 | S1, S2 | Token lookup keeps the last row for a shared token. The real feed has one: `OKCJWILLIAMS` = Jalen Williams and Jaylin Williams (the jersey number is discarded) | two shadow rows with the same token | veto `AMBIGUOUS_PLAYER_TOKEN`, class NONE; S2 counts `ambiguous` |
| D4 | S1 | A `NO_HISTORY` shadow row is labelled `HISTORY_LT_8` | shadow row with status `NO_HISTORY` | veto `NO_HISTORY` |
| D5 | S2 | A rebound leg with `side_ask` null aborts the whole run: `null (null) and number (0.055) cannot be subtracted` (and `null < 0.96` is true in jq, so it is also counted as under 96c) | Protected YES leg with `side_ask: null` | products skip null asks; `ask_missing` count; lint `REB_ASK_MISSING` |
| D6 | S2 | `stacked_players` counts a player with two rebound rungs and no other market (already counted by `dup_player`) | Jokic NO 20+ and YES 6+ in one ticket | a stack needs a rebound leg and a non-rebound leg on one `player_key` |
| D7 | S2 | `dup_player` groups by token only, so one player in two games (the pool spans two slate dates) counts as a duplicate | `26DEC27OKCHOU-HOUJSMITH10-2` and `26DEC28HOUDAL-HOUJSMITH10-2` | group by game + token |
| D8 | S2 | Wave share divides by the total stake; a wave with no stake errors | one ticket with `stake: null` | share null when the total is 0 |
| D9 | S1, S2 | The leg filter reads `.series` only; a rebound leg with no `series` field is skipped. In S2 a non-rebound leg with `player_key` and no `series` errors inside `any(test(...))` | leg without `series` | filter on series or ticker; null series guarded |
| D10 | S1, S2 | `side == "yes"` is case sensitive; `"YES"` is treated as a NO leg | `side: "YES"` | compared lower-case |
| D11 | S2 | **Open, not fixed.** S2 classes legs by cushion only and does not apply S1 vetoes. A vetoed anchor (`INJURY_TAG`, `EMPTY_BOOK`, `NOT_PREGAME`, `YES_NOT_PROT`) counts as a clean anchor. In `FIX_EDGE` the Questionable McDaniels leg is one of the 4 anchors | ticket holding an S1-vetoed anchor | none; join S1 rows by ticker before linting |
| D12 | S1 | **Open, by design.** An empty-string `injury_status` raises `INJURY_TAG` (jq `//` replaces only null and false); `Day-To-Day` is vetoed as well | `injury_status: ""` | none |
| D13 | S1 | **Open, cosmetic.** `anchor_rung` is 0 when expected rebounds are under 6, and is also filled for NO legs | Clingan row | none |

No `//`-on-false defect was found: every `//` in these stages guards a number, string or object.

Effect on real data: the fixed S1 gives the same class and decision on the fixture rows it shares with the final stage except D1 and D2. No leg in the 11:57 AM pool output uses the `OKCJWILLIAMS` token (0 of 114 rows); the receipts were not checked for it. The fixed stages were not run on the real pool or the real receipts.
