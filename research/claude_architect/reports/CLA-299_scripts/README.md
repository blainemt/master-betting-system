# CLA-299 scripts: practical rule prototype, version 2 (follow-through on CLA-268)

Written 2026-12-27, about 2:06–2:28 PM PT, by a Claude Architect parallel worker and its fork. Research, spec and prototype only: nothing here opens a database, sends a quote request, places an order or edits production code. No result for a game dated December 27 or later was opened.

**What ran and what did not.** Every number and every `.jsonl` output in this folder came from single-line `jq` programs pasted inline. The `.jq` files are copies of those programs, saved with a file-writing tool; this runner refuses `jq -f`, so the copies themselves were never executed. `cla299_practical_rule_v2.py` and `tests/test_cla299_practical_rule_v2.py` were written against the `jq` outputs and **have never been executed** (`python3` is refused here). Run them before any use:

```
cd research/claude_architect/reports/CLA-299_scripts
python3 -I -B -m unittest discover -s tests
```

A failing fixture test means the port is wrong, not the report.

## Files

| File | Rows | What it is |
|---|---|---|
| `stage2_sequencer_v2.jq` | | Sequencer that re-offers legs cut by the ticket-size cap. Input: `cla268.practical_rule.leg.v1` rows plus an optional `cla299.practical_rule.cfg.v1` row. Output: `cla299.practical_rule.ticket.v2` rows and one `cla299.practical_rule.seqmeta.v1` row per slate |
| `stage3_requote_guard_v2.jq` | | Re-quote guard as a pure function of one generic row (same-read control when both posted multiples are present). Output `cla299.practical_rule.requote.v2` |
| `stage4_ticket_audit_v2.jq` | | Ticket and Dabble slip audit with expected misses, the Protected Picks switch and the 16-leg check. Output `cla299.practical_rule.audit.v2` |
| `replay_v1_v2_build.jq`, `replay_v1_v2_metrics.jq` | | Build and score eight replay policies (both sequencer versions; safest-first and lowest-ask-first; 8-leg and 2.0x-target builds) |
| `replay_dependence_check.jq` | | Splits a clean-ticket excess into leg calibration, date effects and within-date bunching of misses |
| `prot_floor_by_date_tl.jq`, `prot_floor_by_date_legs_all.jq` | | Protected YES floors by date and ask band, in two ledgers |
| `real_ticket_exp_miss_buckets.jq` | | Real tickets by expected misses at asks, with dollars |
| `replay_v2_tickets.jsonl` | 1,952 | Replay tickets with legs and outcomes, tagged `k` (`v1_p_N8`, `v2_p_N8`, `v1_a_N8`, `v2_a_N8`, `v1_p_T2`, `v2_p_T2`, `v1_a_T2`, `v2_a_T2`) |
| `replay_stage2_v2_panel.jsonl` | 347 | The stage 2 program on the graded panel: 328 tickets and 19 slate summaries |
| `shadow_tickets_v2_2026-12-27.jsonl` | 22 | Today's 21 shadow tickets and one summary row, **ungraded** |
| `multiple_testing_ledger.jsonl` | 9 | Versions tested here, with a summary row |
| `cla299_practical_rule_v2.py` | | Python port. **Never executed** |
| `tests/fixture_legs_v2.jsonl` | 159 | Today's stage 1 rows for 9 games; six ladders hold two admitted rungs |
| `tests/cfg_S1.json` … `cfg_S6.json`, `tests/expected_stage2_v2_S0.jsonl` … `S6.jsonl` | | Stage 2 scenarios and their `jq` outputs |
| `tests/fixture_requote_v2.jsonl`, `tests/expected_requote_v2.jsonl` | 8, 8 | Stage 3 cases |
| `tests/fixture_tickets_v2.jsonl`, `tests/expected_audit_v2.jsonl` | 12, 12 | Stage 4 cases (8 Kalshi tickets, 4 Dabble slips) |
| `tests/test_cla299_practical_rule_v2.py` | | unittest file. **Never executed** |

## Inputs (read only)

| Path | Used for |
|---|---|
| `reports/CLA-268_scripts/stage1_legs_panel.jsonl` | 34,514 graded stage 1 leg rows, Dec 3–26 |
| `reports/CLA-268_scripts/shadow_legs_2026-12-27.jsonl` | 1,295 stage 1 rows from quotes logged 6:08–8:13 AM PT on Dec 27 |
| `reports/CLA-268_scripts/tests/expected_stage1.jsonl` | 57 rows reused in the leg fixture |
| `reports/CLA-175_scripts/tl.jsonl` | Graded legs of real tickets (sections 5 and 6 of the report) |
| `research/loss_autopsy/legs_all.jsonl` | Second ledger, protected-floor cross-check |

## Regenerating the outputs

Paste the body of the named file between single quotes. Paths are relative to `research/claude_architect/reports/`.

| Output | Command |
|---|---|
| `replay_v2_tickets.jsonl` | `jq -s -c '<replay_v1_v2_build.jq>' CLA-268_scripts/stage1_legs_panel.jsonl` |
| replay tables | `jq -s -c '<replay_v1_v2_metrics.jq>' CLA-299_scripts/replay_v2_tickets.jsonl` |
| decomposition | `jq -s -c '<replay_dependence_check.jq>' CLA-299_scripts/replay_v2_tickets.jsonl` |
| `replay_stage2_v2_panel.jsonl` | `jq -c 'select(.y != null and .source != "d26_res")' CLA-268_scripts/stage1_legs_panel.jsonl \| jq -s -c '<stage2_sequencer_v2.jq>'` |
| `shadow_tickets_v2_2026-12-27.jsonl` | `jq -s -c '<stage2_sequencer_v2.jq>' CLA-268_scripts/shadow_legs_2026-12-27.jsonl` |
| `tests/expected_stage2_v2_S0.jsonl` | `jq -s -c '<stage2_sequencer_v2.jq>' CLA-299_scripts/tests/fixture_legs_v2.jsonl` |
| `tests/expected_stage2_v2_S<n>.jsonl`, n = 1…6 | `cat CLA-299_scripts/tests/fixture_legs_v2.jsonl CLA-299_scripts/tests/cfg_S<n>.json \| jq -s -c '<stage2_sequencer_v2.jq>'` |
| `tests/expected_requote_v2.jsonl` | `jq -c '<stage3_requote_guard_v2.jq>' CLA-299_scripts/tests/fixture_requote_v2.jsonl` |
| `tests/expected_audit_v2.jsonl` | `jq -c '<stage4_ticket_audit_v2.jq>' CLA-299_scripts/tests/fixture_tickets_v2.jsonl` |
| protected-floor tables | `jq -s -c '<prot_floor_by_date_tl.jq>' CLA-175_scripts/tl.jsonl`; `jq -s -c '<prot_floor_by_date_legs_all.jq>' ../../loss_autopsy/legs_all.jsonl` |
| real-ticket table | `jq -s -c '<real_ticket_exp_miss_buckets.jq>' CLA-175_scripts/tl.jsonl` |

## Config row (`cla299.practical_rule.cfg.v1`), all fields optional

| Field | Default | Meaning |
|---|---|---|
| `n_max`, `n_min` | 8, 4 | Added legs per ticket |
| `stake_usd` | 5 | Example stake in dollars |
| `unit_cap`, `exposure` | 1, `{}` | A player whose `exposure` count is at `unit_cap` is skipped (`UNIT_AT_CAP`) |
| `capped` | `[]` | Rungs at their exposure cap, as `ticker\|side`. A player whose safest rung is listed is skipped (`RUNG_AT_CAP`); the tighter rung is never offered |
| `base` | `[]` | Legs already on the ticket (`tk`, `sd`). Their players are skipped (`ON_BASE`); their games are closed unless `allow_same_game` |
| `allow_same_game` | false | Lets other players from base games in, after all new-game heads, tier `SAME_GAME_OTHER_PLAYER` |
| `include_pad` | false | Adds `PAD` legs (cost ratio above 1.25) to the pool |
| `max_tickets` | 0 | 0 = no cap; with a base the default is one ticket |

## Golden values (all from the `jq` runs of 2026-12-27)

| Quantity | Value |
|---|---|
| Version 1 reproduced | 214 tickets, 1,522 legs, 119 clean against 115.8; lowest-ask 2.0x build 85 against 72.6 on 163 tickets |
| Version 2, safest first, 8 legs | 328 tickets, 17 dates, 2,445 legs of 2,587 admitted units; leg hit 0.913 against mid 0.907 (ask 0.915); Brier 0.0783; 169 clean against 163.1 (mids) and 173.4 (asks); +1.8 pp (SE 2.1); mean posted 2.010x; $0.978 per $1 |
| Version 2 by block | Dec 3–10: 60 of 133 (63.2 expected); Dec 11–17: 50 of 89 (45.3); Dec 18–25: 44 of 78 (41.4); Dec 26: 15 of 28 (13.3) |
| Version 2 by build rank | rank 0: mid 0.953, hit 0.960, 12 of 17 (11.9); 1–2: 0.943 / 0.933; 3–5: 0.929 / 0.921; 6–9: 0.913 / 0.920; 10+: 0.886 / 0.899, 74 of 160 (65.4) |
| First K tickets per slate, mean mid v1 → v2 | K 5: 0.938 → 0.940; K 8: 0.929 → 0.932; K 12: 0.918 → 0.924 |
| Misses per version 2 ticket | 0: 169; 1: 116; 2: 35; 3: 6; 4: 2 |
| Lowest ask first | v1 2.0x: +7.6 pp (SE 3.5), blocks +13.2 / +8.9 / −0.7 / −2.3; v2 2.0x: 173 against 161.0 of 360, +3.3 (2.5); v1 8 legs: 98 against 84.9 of 214, +6.1 (2.5); v2 8 legs: 143 against 126.2 of 324, +5.2 (2.5) |
| Decomposition of the v1 2.0x lead | 85 clean; 72.6 expected; 77.2 after pooled rescaling of misses; 79.1 after per-date rescaling; variance ratio of misses per ticket 1.109 |
| Protected YES floors, unique placed legs from Dec 21 (`tl.jsonl`) | 85–95¢: 492 legs, ask 0.901, hit 0.846 (−5.55 pp; binomial SE 1.63; date-clustered SE 0.70 on 5 dates); 96¢+: 91 of 91; under 85¢: 195 legs, ask 0.805, hit 0.718 |
| Same, 85–95¢ by date | Dec 21: 151 of 182; Dec 22: 8 of 9; Dec 23: 103 of 121; Dec 25: 41 of 48; Dec 26: 113 of 132 |
| Real tickets by expected misses at asks | under 0.69: 8 tickets, $8.94, 2 wins; 0.69–2: 26, $62.73, 5 wins, $55.03 back; 2–4: 97, $187.13, 0 wins; 4+: 282, $485.88, 0 wins |
| Real tickets, 2+ expected misses | 379 tickets, $673.00 staked, 0 wins against 4.36 expected at asks; 2,141 misses against 1,961.5 expected |
| Dec 27 shadow, version 2 | 21 tickets (19 of 8 legs, one of 6, one of 4), 162 legs, posted 1.4761x–3.2674x; expected leg hits 145.86 (variance 14.38); expected clean 9.556 at mids, 10.284 at asks; $105.00 of example stakes |
| Fixture, stage 2 S0 | 4 tickets (8, 8, 8, 6 legs): posted 1.6074x / 1.9555x / 2.2373x / 1.8753x; survival at mids 0.5898 / 0.4735 / 0.4134 / 0.5013; payout on $5.00 $7.79 / $9.41 / $10.72 / $9.04 |
| Fixture, S1 (Oubre NO 5+ capped) | Oubre skipped, `RUNG_AT_CAP`, 1 tighter rung not offered; ticket 0 takes Siakam NO 5+; posted 1.6244x, survival 0.5837 |
| Fixture, S3 / S4 (base of two legs) | S3: 7 added, posted 1.7472x, survival 0.5338; S4: 8 added, step 8 is Siakam NO 5+ as `SAME_GAME_OTHER_PLAYER`, posted 1.8392x, survival 0.5044 |
| Fixture, S5 / S6 | S5: 54 units, 5 tickets, 36 legs, ticket 0 has 6 padded legs (1.3588x, 0.6627); S6: 3 tickets of 4 legs (1.2149x, 1.2408x, 1.2408x) |

## Traps

- **Do not grade the Dec 27 shadow files from a research worker.** The standing order keeps results for games from December 27 onward closed to research. Ask the owner first.
- The two Dec 27 shadow ticket files (CLA-268's and this one) draw on the same 162 players. They are one forward test.
- The version 2 stage builds by leg count. The 2.0x-target builds exist only in `replay_v1_v2_build.jq`, where the re-offer builder stops a slate at the first ticket whose heads cannot reach the target.
- A slate needs admitted legs in at least 4 games to yield a ticket (Dec 9 and Dec 22 yield none).
- The real-ticket ledger stores no bid, so expected misses there use asks and are a lower bound. The audit stage uses the mid when a bid is present.
- Protected-floor tables dedupe by market and side, first appearance. Counting ticket-leg rows instead repeats legs across tickets.
- In `jq`, `input_filename` with several explicit file arguments gives a per-file summary in one call; a glob as a `jq` argument is refused in this runner.
