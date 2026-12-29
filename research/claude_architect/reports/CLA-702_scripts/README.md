# CLA-702 scripts: gate v3 prototype and follow-through tests on CLA-675

Report: `../cla-702_implementation_prototype_follow_through_on_report_cla_675_li.md`. Research, spec and prototype
only: no SQLite, no RFQ, no order, no daemon touched, no production code edited, nothing committed.
`python3` is refused in this runner, so every number comes from inline `jq`. `gate702.py` and
`test_gate702.py` are **not executed**; their parity expectations are the jq stage outputs in `fixtures/`.

## Inputs

| Input | Rows | Use |
|---|---:|---|
| `../CLA-675_scripts/paths.jsonl` | 32,356 legs (NBA 15,312, NCAAB 14,615, NHL 2,429; Dec 3–26) | Full pre-tip Kalshi quote paths `q = [t, ask, bid, cal_p, injury, proj_min, model_generated]` with outcome `y` |
| `../CLA-453_scripts/legs453.jsonl` | 10,953 placed ticket-legs (Dec 3–26) | Real placed Kalshi legs with placement ask, bid, width, quote class, leg class (`cls`), ticket id, stake, outcome |

**Holdout.** No outcome for any game on or after 2026-12-27 was read. `paths.jsonl` ends on Dec 26 (tip before
Dec 27) and `legs453.jsonl` covers Dec 3–26.

**Clock.** In `paths.jsonl`, `t` and `tip` are true epoch − 28,800 s (CLA-654/686): the PT wall clock parsed as UTC.
So `(t % 86400)/3600` is the PT hour, and `floor(tip/86400)*86400 + H*3600` is H:00 PT on the slate day. Durations
(`tip − t`) are unaffected.

## Files

| File | Rows | What |
|---|---:|---|
| `r702.jsonl` | 69,203 | One row per leg × screen hour H ∈ {8, 11, 14} PT: screen pass (`sp`, clean book and mid ≥ 0.90 at the latest quote within 3 h before H:00), placement pass (`pp`, same test at the last pre-tip quote), screen/placement ask and mid, outcome (program `e1_r702_rows.jq`) |
| `t1_rebuild_vs_requote.json` | 6 | Stale screen / re-quote KEEP / DROP / ADD_LATE (moved in, new) / full rebuild cells by H and window |
| (`t1b`, printed only) | 6 | Supply per slate: screen pass, keep, rebuild, rebuild ÷ keep |
| `t2_placed_leg_gate.json` | 1 | v2-style verdicts on real placed legs (`legs453`), pooled and by window |
| `t2b_placed_ticket_gate.json` | 1 | Ticket-level: tickets with a failing leg, tickets lost only on failing legs, by rule and date |
| `t2c_miss_attribution.json` | 1 | Miss attribution by gate verdict on placed legs; program `programs/t2c_miss_attribution.jq` (run as `jq -s -c '<body>' …/CLA-453_scripts/legs453.jsonl`), saved by the main thread |
| `t3_rebuild_by_class.json` | 20 | KEEP vs ADD_LATE calibration by H and leg class (n ≥ 150) |
| `t4_place_clock_pt.json` | 12 | Placement-mid calibration by sport × PT clock block of the placement quote |
| `t5_dabble16_policy_replay.json` | 1 | Dabble 16 replay at the 11 AM screen: stale, re-quote keep, rebuild; with and without NCAAB |
| `stage_a_inputs.jsonl` | 8,924 | `cla702.gate_input.v1` rows: 11 AM PT screen, last pre-tip quote as placement, `now = t_place + 60`, venue `research`, `prot_twin` true |
| `shadow_research_rebuilt.jsonl` | 8,924 | `cla702.gate_leg.v3` rows from stage B in rebuilt-pool mode |
| `shadow_research_rebuilt_v2.jsonl` | 8,924 | Same after adding the `ncaab_calp_cap` switch; `cmp` identical to the line above |
| `t6_gate_v3_replay.json` | 1 | Hit, `p_leg`, gaps and flags by action, pooled and by window |
| `t7_placer_vs_v3.json` | 2 | Placer today (ask ≥ 0.90, width ≤ 8c) at the ask vs v3 at the mid; legs the placer admits and v3 rejects, by rule |
| `t7b_r1b_split.json` | 8 | R1b drops split into mid-below-floor and NCAAB cal_p-cap-only, by sport and window |
| `programs/*.jq` | 13 | Every program verbatim, one line each (no headers) |
| `fixtures/gate_inputs.jsonl` | 39 | 17 real rows from `stage_a_inputs.jsonl` (`real_rows.jsonl`, `pool_t = now − 600` baked in) + 22 synthetic edge rows (`syn_rows.jsonl`, built from the real KEEP row `CHIJSMITH25-5:no`); each row has an `fx` id |
| `fixtures/gate_expected.jsonl` | 39 | Bare stage B over the fixture inputs (copies `fx`) |
| `gate702.py` | 290 | Python port of stage B + `derive_leg_class`, `assemble_kalshi_ticket`, `dabble_finalize` (not executed) |
| `test_gate702.py` | 245 | unittest: jq parity on all 39 fixtures, edge cases, ticket assembler, Dabble 16 (not executed) |
| `desk_check_gate675.md` | 47 | Defects in the CLA-675 v2 prototype, and a line-by-line check of this port against the jq |

Fixture actions confirmed in `gate_expected.jsonl` (17 of 17 actions): ADD_LATE, BLOCK_LIVE, BLOCK_SPORT,
BLOCK_SPORT_NONCORE, DROP_ASK_GT98, DROP_BOOK, DROP_NOT_PROT, DROP_PLAYER_NO, DROP_PROT_BAND, DROP_REQUOTE, HOLD_BOOK,
HOLD_NEWS, HOLD_REQUOTE, HOLD_RESCREEN, HOLD_SHARP, HOLD_TIP, KEEP. Edges: an exact 5c book passes, an exact 0.90 mid
passes a 0.90 floor, a `*PROT` ticker at 95c is `DROP_PROT_BAND` and at 97/95 is `KEEP`, a null screen is `ADD_LATE`,
NCAAB mid 0.93 / cal_p 0.88 is `DROP_REQUOTE` with the cap and `KEEP` with `ncaab_calp_cap: false`.

## The `ncaab_calp_cap` switch

Stage B qualifies NCAAB on `min(cal_p, mid)` unless the row sets `ncaab_calp_cap: false` (absent or null keeps the cap,
so every earlier output is unchanged; `shadow_research_rebuilt_v2.jsonl` is byte-identical to the original).
**Recommended value: false.** In T7b, NCAAB legs dropped only by the cal_p cap (mid ≥ 0.90) hit 93.3% (train, 566
legs) and 92.8% (test, 321 legs), calibrated to their mid, which matches CLA-691 (mid-vs-model veto wrong). The jq
test is `($x.ncaab_calp_cap != false)`; do not write it as `(.ncaab_calp_cap // true)`, because jq `//` treats
false as missing and the switch could then never be turned off. NCAAB stays blocked on live Kalshi tickets either way.

## Re-running

The runner refuses shell variables, `jq -f` and `cd` with redirects, so paste each program body inline and type
absolute paths. `D` below stands for `/workspace/master-betting/research/claude_architect/reports`.

| Program | Mode | Input → output |
|---|---|---|
| `e1_r702_rows.jq` | `jq -c` | `D/CLA-675_scripts/paths.jsonl` → `D/CLA-702_scripts/r702.jsonl` |
| `t1_rebuild_vs_requote.jq` | `jq -s -c` | `r702.jsonl` → `t1_rebuild_vs_requote.json` |
| `t1b_supply_per_slate.jq` | `jq -s -c` | `r702.jsonl` → stdout |
| `t2_placed_leg_gate.jq` | `jq -s -c` | `D/CLA-453_scripts/legs453.jsonl` → `t2_placed_leg_gate.json` |
| `t2b_placed_ticket_gate.jq` | `jq -s -c` | `legs453.jsonl` → `t2b_placed_ticket_gate.json` |
| `t3_rebuild_by_class.jq` | `jq -s -c` | `r702.jsonl` → `t3_rebuild_by_class.json` |
| `t4_place_clock_pt.jq` | `jq -s -c` | `paths.jsonl` → `t4_place_clock_pt.json` |
| `t5_dabble16_policy_replay.jq` | `jq -s -c` | `r702.jsonl` → `t5_dabble16_policy_replay.json` |
| `stage_a_inputs.jq` | `jq -c` | `paths.jsonl` → `stage_a_inputs.jsonl` |
| `stage_b_gate_v3.jq` | `jq -c` | rebuilt-pool replay mode: prefix the body with `(. + {pool_t:(.now - 600)}) | ` and run on `stage_a_inputs.jsonl` → `shadow_research_rebuilt.jsonl`. Bare body (pool_t taken from the row) on `fixtures/gate_inputs.jsonl` → `fixtures/gate_expected.jsonl`, with the body wrapped as `.fx as $fxid | ( BODY ) | . + {fx:$fxid}` |
| `t6_gate_v3_replay.jq` | `jq -s -c` | `shadow_research_rebuilt.jsonl` → `t6_gate_v3_replay.json` |
| `t7_placer_vs_v3.jq` | `jq -s -c` | `shadow_research_rebuilt.jsonl` → `t7_placer_vs_v3.json` |
| `t7b_r1b_split.jq` | `jq -s -c` | `shadow_research_rebuilt.jsonl` → `t7b_r1b_split.json` |

Note: the outputs `t1`–`t7b` and `shadow_research_rebuilt.jsonl` were produced before the `ncaab_calp_cap` edit; the
saved `stage_b_gate_v3.jq` is the edited body, which reproduces them byte for byte (checked with `cmp`).

Python, once python3 is allowed:
`python3 -m unittest /workspace/master-betting/research/claude_architect/reports/CLA-702_scripts/test_gate702.py`
