# CLA-739 scripts and extracts

Claude Architect worker 3, 2026-12-28. Research only. Every program ran as an inline `jq` one-liner from absolute paths. No SQLite database, `-wal`/`-shm` file, parquet file or protected app was opened. No network call, order or RFQ, no production edit, no daemon touched, no git command. All graded data is dated 2026-12-26 or earlier.

## Extracts

| File | Rows | What it is |
|---|---:|---|
| `placed_ticket_legs.jsonl` | 21,753 | One row per graded (hit/miss) ticket-leg from the `leg_grades` rows of `data/real_kalshi_combos.jsonl` (`is_correction != true`), leg date ≤ 2026-12-26 from the ticker date token. Fields: `t` ticket, `l` market:side, `mt` market ticker, `ser` series, `prot`, `sp` sport, `d`, `a` side ask, `mp` model_p, `y`, `ev` expiration value. 482 tickets, 8,781 unique legs. **Trap:** 89 ticket tickers repeat across `leg_grades` rows, so always `group_by(.t) | map(unique_by(.l))` before ticket work. |
| `twin_patterns.txt` | 974 | `"ticker":"<standard twin>"` grep patterns: every placed `*PROT` YES market with `PROT` removed from the series. |
| `twin_quotes.jsonl` | 577 | Standard-twin forward-tracker quotes, YES side, pre-tip only: first (`t0,a0,b0`) and last (`t1,a1,b1`) quote, plus `mp1`, `cp1`, game id. Only NBA twins exist in the tracker, all Dec 21–26. |
| `prot_twin_join.jsonl` | 577 | Unique placed `*PROT` YES legs joined to their twin. `a` = mean placed ask across tickets, `m1`/`w1` = twin last pre-tip mid and width, `m0` = twin first-quote mid, `occ` ticket copies, `kills` copies on which it missed. |
| `nfl_yes_legs_script.jsonl` | 1,541 | NFL YES volume-prop ticket-legs (REC, RECYDS, RSHYDS, PASS*, RRYDS, TD; `*PROT` and standard) joined to nflverse `data/raw/nfl_games.csv` closing spread and total. Kalshi codes map JAX→JAC and LA→LAR. `tt` team implied total = total/2 ± spread/2 (`spread_line` positive = home favoured), `gt` game total, `pts` realised team points. All 1,541 matched. |
| `tracker_last_pretip_model.jsonl` | 18,146 | Forward tracker, non-NCAAB, last pre-tip row per leg with ask, bid > 0 and `model_p`, tip ≤ Dec 26. |
| `tracker_graded_model.jsonl` | 11,858 | The above joined to `results.jsonl`, ask ≥ 0.80. `y` = (result == side), `m` mid, `w` width. |
| `multiple_testing_ledger.jsonl` | 5 | Looks per family (88 in total). |

## Programs (verbatim, one line each)

Extract E1 (placed ticket-legs):
```
grep '"row_type": "leg_grades"' data/real_kalshi_combos.jsonl | jq -c 'select(.is_correction != true) | .ticker as $t | .legs[] | select(.outcome == "hit" or .outcome == "miss") | (.market_ticker|split("-")) as $p | ($p[1][0:7]) as $dt | select($dt|test("^26(NOV|DEC)[0-9]{2}")) | (if ($dt|startswith("26NOV")) then "2026-11-" + $dt[5:7] else "2026-12-" + $dt[5:7] end) as $d | select($d <= "2026-12-26") | {t:$t, l:(.market_ticker + ":" + .side), mt:.market_ticker, side, ser:.series, prot:(.series|test("PROT")), sp:.sport_from_series, d:$d, a:.side_ask, mp:.model_p, y:(if .outcome=="hit" then 1 else 0 end), ev:.expiration_value}'
```

Extract E2 (twin quotes):
```
grep -h -F -f twin_patterns.txt research/forward_tracker/log.jsonl | jq -c 'select(.side=="yes" and .ask != null and .tip != null) | {tk:.ticker, t:(.logged_at[0:19]), tip:(.tip[0:19]), a:.ask, b:.bid, mp:.model_p, cp:.cal_p, g:.game_id} | select(.t < .tip)' | jq -s -c 'group_by(.tk) | map(sort_by(.t) | {tk:.[0].tk, g:.[0].g, tip:.[0].tip, nq:length, t0:.[0].t, a0:.[0].a, b0:.[0].b, t1:.[-1].t, a1:.[-1].a, b1:.[-1].b, mp1:.[-1].mp, cp1:.[-1].cp}) | .[]'
```
Both `logged_at` and `tip` carry `-08:00`, so comparing the first 19 characters is a like-for-like Pacific comparison (this avoids the `mktime %z` trap).

Game-clustered statistic used everywhere (`ev` = Kalshi event token, or tracker `game_id`):
```
def cl(f): length as $n | (map(f)|add/$n) as $m | (group_by(.ev) | map(map(f - $m)|add) | map(.*.)|add|sqrt/$n) as $se | {pp:($m*100), t:($m/$se)};
```

The cell programs for each section are in the report appendix.
