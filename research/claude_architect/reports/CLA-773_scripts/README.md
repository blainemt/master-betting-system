# CLA-773 scripts: live/sharp/news layer on the CLA-741 v2.1 kept set

Report: `../cla-773_live_and_sharp_market_integration_follow_through_on_report_c.md`. Research only. No SQLite file, `-wal`/`-shm`, parquet or protected app was opened. No order, RFQ or network call. No production file edited. No Dec 27+ outcome read. Every number came from an inline one-line `jq` program with absolute paths. `cla773_live_layer.py` was **not executed** (python3 needs approval in this runner); its `__main__` holds five fixture assertions.

`R` = `/workspace/master-betting/research/claude_architect/reports`, `S` = `R/CLA-773_scripts`.

## Panel `j773.jsonl` (10,953 rows)

`cat R/CLA-765_scripts/l765.jsonl R/CLA-741_scripts/j741.jsonl | jq -n -c 'reduce inputs as $r ({N:{},L:[]}; if ($r|has("live020")) then .N[$r.ticket+"|"+$r.tk] = $r else .L += [$r] end) | .N as $N | .L[] | ($N[.ticket+"|"+.tk]) as $n | . + {j:($n!=null), p2:$n.p2, lead765:$n.lead, mnow:$n.mnow, m60:$n.m60, qage:$n.age, T:$n.T, tmN:$n.tmN, tmK:$n.tmK, tmA:$n.tmA, st:$n.st, rw1:$n.rw1, r96:$n.r96, g708:$n.g708, nk:$n.nk, nkap:$n.nkap, nkall:$n.nkall, live020:$n.live020} | . + {keep_v2:((if .tip == null then .act90_tipopen else .act90 end) == "PASS")} | . + {keep_b2:(.keep_v2 or (.cls=="PROT_FLOOR_YES" and .a!=null and .a >= 0.96 and .b!=null and .b >= 0.30 and .lead_min!=null and .lead_min > 0))}' > S/j773.jsonl`

Check values (reproduce CLA-741): joined 10,953/10,953; keep_v2 1,578 ticket-legs; keep_b2 1,741; unique keep_b2 927, 879 hits, mean ask 0.9368. Ticket replay: 116 tickets ≥ 2 kept legs, 68 all-hit, Σ Π ask 58.65, z +2.05.

Fields added from l765 (all pre-placement except `y`): `mnow`/`m60` tracker mid now and 60 min earlier (steam), `qage` tracker quote age (min), `lead765` j650 lead to tip (min; covers 514 of 857 NFL rows), `tmN`/`tmK`/`tmA` teammate news count/knowable/age (NBA props only, rows exist only where some teammate news exists), `nk`/`nkall` news public but not yet in our snapshot, `rw1` re-placed after a ≥ 2c rise, `live020` first 20 live minutes. `lm` (post-placement last mid) is **not** used: it is post-placement.

## Outputs

| File | What | Check |
|---|---|---|
| `c1_state_cuts.json` | Unique legs: keep_b2, pregame *PROT 90–95c, removed pregame ≥ 85c; cuts by steam, quote age, lead, news, rw1, live020 | keep_b2 steam against3 n 0; *PROT 90–95 unseen news −18.7 (6.9) |
| `c2_clock_nfl.json` | NFL/NCAAF clock coverage from j650 lead; kept legs by clock; clock agreement | live 96 ticket-legs, −12.1 (4.2); lead_min − lead765 p05/p50/p95 = 0 |
| `c3_ticket_live_layer.json` | Ticket two-sided: v2+B2 vs v2+B2+L | 109 tickets, 64 all-hit vs 54.22, z +2.20 |
| `c4_live_layer_components.json` | L components (clock, news unseen, rebuy, steam) on kept legs; source coverage by class | unique flagged 38, 4 misses vs 2.4 expected |
| `c5_walkforward_brier.json` | Halves and expanding-window offset on flagged legs; calibration bands | ΔBrier +1e-4 (n 38) |
| `c6_prot_timing_news.json` | *PROT 90–95c news × lead. **Its `prot96_pre.by_lead/by_news` are wrong** (jq precedence: `[.[0]|ld, length]`); use c6b | — |
| `c6b_prot96_exposure_fixed.json` | Pregame *PROT 96c+ exposure by lead and news | 65/65, 26 games, median lead 103 min |
| `c7_flat_observed_no_ceiling.json` | Kept NO ceilings with flat observed steam vs mid by half, sport, width | E +4.5 (1.3), L +0.5 (2.2) |
| `c8_steam_vs_gate_actions.json` | Where steam ≥ 3c legs land in the v2 gate | against 11, 9 DROP_FLOOR_ON_MID, 0 kept |
| `multiple_testing_ledger.jsonl` | 106 looks | 0 promotions |
| `cla773_live_layer.py` | Unexecuted stdlib prototype of the layer | 5 assertions |

## jq traps met here

- `[.[0]|ld, length]` parses as `.[0] | (ld, length)` and returns the key count of the row (48). Write `[(.[0]|ld), length]`.
- Group-then-unique vs unique-then-group give different counts when one contract was placed both before and after the start (c2 counts 10 kept NFL legs ever placed live; c4 counts 6 first placed live).
