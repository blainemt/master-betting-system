# CLA-882 scripts and outputs

Claude Architect Worker 3, 2026-12-30. Every number in the report comes from single-line `jq` programs run with absolute paths. `python3` needed approval in this runner, so there is no Python port of v2.1; CLA-797's port is unexecuted and one version behind.

I opened no SQLite database, `-wal`/`-shm` file, parquet file or protected app, made no network call, order or RFQ, and edited no production file.

`R` = `/workspace/master-betting/research/claude_architect/reports`, `D` = `/workspace/master-betting/data`. Type both in full when pasting: the runner refuses shell variables.

**Seal.** Outcomes were read for the Dec 23 slate only (tickers with tokens `26DEC23`–`26DEC26`). `cf882.jsonl` is a slim extract of fill-time fields; it holds no result field. Dec 27–29 rows were used for clocks, quotes, starts, phase, injury and state stamps and Protected Picks flags only.

## Files

| File | Rows | What |
|---|---:|---|
| `cf882.jsonl` | 193 | Slim `combo_fill` rows, slates Dec 23 and 25–29 (185 have legs) |
| `stage_p882.jq` | | Stage P (prep): `cat <inputs> \| jq -n -c '<body>'` |
| `stage_g882.jq` | | Stage G (gates): `jq -c '<body>' prep.jsonl` |
| `stage_t882.jq` | | Stage T (tickets): `jq -s -c '<body>' legs.jsonl` |
| `prep882.jsonl` | 9,565 | Stage P output on the real rows |
| `replay882.jsonl` | 9,565 | Stage G output (`cla882.asof_live.v2_1`) |
| `tickets882.jsonl` | 185 | Stage T output (`cla882.asof_ticket.v2_1`) |
| `g23.jsonl` | | Dec 23 leg rows joined to results (`y`) |
| `out_t1_dec23_graded.json` | | Report §2 |
| `out_c2_gate_census_by_slate.json`, `out_c3_detail.json`, `out_c4_ticket_census.json` | | Report §3 |
| `fixtures882_base.jsonl` | | CLA-797 fixtures with `ticket_mode: "live"` and a state stamp added to the live ticket |
| `fixtures882_new.jsonl` | 3 tickets, 12 legs | New-branch fixtures (FIX_F, FIX_G, FIX_H) |
| `fix_prep882.jsonl`, `fixtures882_out.jsonl`, `fixtures882_tickets.jsonl` | | Stage outputs on the fixtures |
| `multiple_testing_ledger.jsonl` | | Tested families |

## How to run

`jq -f` is refused here, so paste each file's body inline. One program over about 10,000 characters is refused by the command parser ("Parser aborted"), which is why the stage is split.

```
cat R/CLA-797_scripts/overrides797.jsonl R/CLA-689_scripts/sched689.jsonl R/CLA-689_scripts/ev689c.jsonl R/CLA-882_scripts/cf882.jsonl | jq -n -c '<stage_p882.jq>' > R/CLA-882_scripts/prep882.jsonl
jq -c '<stage_g882.jq>' R/CLA-882_scripts/prep882.jsonl > R/CLA-882_scripts/replay882.jsonl
jq -s -c '<stage_t882.jq>' R/CLA-882_scripts/replay882.jsonl > R/CLA-882_scripts/tickets882.jsonl
```

Fixtures: the same three calls with `fixtures882_base.jsonl fixtures882_new.jsonl` as the stage P input.

Optional config row anywhere in the stage P input: `{"cfg882": {"ncaab_live": true}}`. This parse was **not executed**; the switch was exercised on the stage G side by setting `.ncaab_live = true` on the Dec 29 prepared rows.

### E1 slim fill extract
```
grep -h '"combo_fill"' D/real_kalshi_combos.jsonl | jq -c 'select(.event == "combo_fill" and ((.slate_date // "") | test("2026-12-2[356789]"))) | {slate_date, tag, ticker: (.ticker // .market_ticker), order: {created_time: (.order.created_time? // null)}, fills: [{created_time: (.fills[0]?.created_time? // null)}], order_id: (.order_id // .order.order_id? // null), ts_pt, ts_utc, live, protected_picks, n_live_legs, n_pregame_legs, prebet_audit_verdict, placement_audit_flags, placer, legs: [.legs[]? | {ticker: (.ticker // .market_ticker), side, side_bid, side_ask, bid, ask, yes_bid, yes_ask, no_bid, no_ask, tip, start_time, start_utc, start_source, occurrence_utc, sharp_commence_utc, game_tip_utc, phase, is_live, injury_status, injury_fetched_at, sharp_age_min, sharp_p, sharp_source, protected, leg_pp: .protected_picks, quoted_state_at, has_state: ((.game_state_detail // .game_state // .live_detail // null) != null), status}]}' > R/CLA-882_scripts/cf882.jsonl
```

### J1 Dec 23 graded join
```
cat R/CLA-882_scripts/replay882.jsonl /workspace/master-betting/research/loss_autopsy/legs_all.jsonl | jq -n -c 'reduce inputs as $r ({L: [], Y: {}}; if ($r|has("schema")) then (if $r.slate == "2026-12-23" then .L += [$r] else . end) elif ($r.slate_date // "") == "2026-12-23" and ($r.result == "hit" or $r.result == "miss") and $r.combo != null and (($r.ticker // "")|test("-26DEC2[3-6]")) then .Y[$r.combo + "|" + $r.ticker + "|" + $r.side] = (if $r.result == "hit" then 1 else 0 end) else . end) | . as $D | $D.L[] | . + {y: ($D.Y[(.c // "") + "|" + .leg_key] // null)} | select(.y != null)' > R/CLA-882_scripts/g23.jsonl
```

### T1 Dec 23 cells
De-duplicate `g23.jsonl` by `leg_key` at the earliest `placed_utc`, then cell by `g_final`, by first reason, by phase among legal legs (`g0 == []`), and by `*PROT` price class. Each cell reports n, games, hit, mean ask, a game-clustered z of mean(y − ask), Brier at the ask, misses and expected misses. Ignore z on one-game cells (the output prints a huge number when the cluster variance is zero).

### Regression assertions
The CLA-797 test runner (its README, "Unit-test runner"), with the ticket match changed to `(.schema|test("ticket")) and .tag == $x.ticket`, fed `fixtures882_out.jsonl`, `fixtures882_tickets.jsonl` and `CLA-797_scripts/fixtures797_expected.jsonl`. Result: `{"tests":19,"passed":19,"failures":[]}`.

The 12 new fixture legs have no expected file yet; they were checked by reading `fixtures882_out.jsonl` (report §5).

## Traps found this pass

- **Ticket `live` is the order mode on the new placer's rows.** It is true on 105 of 106 Dec 27–29 tickets, including tickets whose legs are all pregame. Do not read it as "in-play ticket".
- **Timestamps come in five shapes** across fill rows: `…:SSZ`, `…:SS.ffffffZ`, `…:SS±HH:MM`, `…:SS.ffffff±HH:MM`, and `…THH:MMZ` with no seconds (Dec 23 tips, Dec 29 `game_tip_utc`). CLA-797's `ts` fails on the last.
- **`occurrence_utc` is not a start.** On Dec 26–29 rows it is the start plus 170 minutes. Leg `start_utc` equals `sharp_commence_utc` where both exist, but 96 Dec 28 legs carry a `start_utc` 170–180 minutes late.
- **`sharp_age_min` is exactly 0 on 133 of 291 legs** that have it; treat it as a cache age, not a poll age.
- **Dec 29 fill rows from the `RINSER` and `RETRY` paths have no start field at all** (997 legs).
- **Sum the census in jq.** `legs` on a fill row can be empty: 193 fill rows, 185 with legs.
