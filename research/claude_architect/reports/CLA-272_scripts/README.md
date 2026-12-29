# CLA-272 source-status prototype: helper files

`S` = `research/claude_architect/reports/CLA-272_scripts`. `S182`, `S185` are the matching folders of CLA-182 and CLA-185.

## What ran and what did not

- **Ran:** the jq stage programs (`stage_*.jq`, `build_*.jq`, `adapter_hist.jq`), each pasted inline as a single-line program. They produced every shadow file, every fixture under `tests/` and every number in the report.
- **Did not run:** `cla272_source_status.py` and `test_cla272_source_status.py`. Python is refused in this research runner, and so is `jq -f`, so the saved `.jq` files were executed by pasting their bodies, not from disk. Run `python3 cla272_source_status.py --selftest` and `python3 -m unittest test_cla272_source_status.py` before any use; the tests assert equality with the jq outputs.
- No SQLite database or parquet file was opened. Nothing here places orders or sends RFQs: `action` is always `none` and `stake_usd` is always 0.

## Files

| File | Rows | What it is |
|---|---:|---|
| `stage_a_normalise.jq` | | Tracker log row to slim quote row (epoch times, player and team) |
| `stage_a1_asof_inputs.jq` | | `runs.jsonl` + stage A rows to one status-input row per leg at a fixed as-of time (constant `2026-12-27T17:22:00Z`; change it per run) |
| `build_hist_t60.jq` | | History variant of A1: every tracker leg as of tip minus 60 minutes, with the tracker result |
| `build_placed_ticket_legs.jq` | | Placed variant of A1: every placed ticket-leg as of its placement time |
| `stage_a2_player_label.jq` | | Player-level injury label roll-up (`pinj`), run with `jq -s` |
| `adapter_hist.jq` | | Prefix for stage B on history rows: `y`, `void`, `d` from the tracker result |
| `stage_b_status.jq` | | Status-input row to `cla272.source_status.v3` row |
| `stage_c_sport_board.jq`, `stage_c_player_board.jq` | | `cla272.source_board.v1` (one row per core sport) and `cla272.player_status.v1` (one row per player), run with `jq -s` |
| `stage_d_ticket.jq` | | Ticket or slip roll-up, `cla272.ticket_status.v1`, run with `jq -s` |
| `stage_e_postmortem.jq` | | Post-mortem table by status and flag, `cla272.postmortem.v1`, run with `jq -s` |
| `stage_a_quotes_2026-12-27.jsonl` | 3,337 | Stage A output for the Dec 27 slate |
| `in_today_2026-12-27.jsonl`, `in2_today_2026-12-27.jsonl` | 1,310 | A1 and A2 outputs, as of 09:22 PT Dec 27 |
| `in_hist_t60.jsonl`, `in2_hist_t60.jsonl` | 32,773 | History inputs before and after the roll-up |
| `in_placed_ticket_legs.jsonl`, `in2_placed_ticket_legs.jsonl` | 11,130 | Placed ticket-leg inputs before and after the roll-up |
| `shadow_source_status_2026-12-27.jsonl` | 1,310 | Stage B rows for today's candidate legs (ungraded; forward-test marker) |
| `source_board_2026-12-27.jsonl` | 6 | Sport board for today |
| `player_board_2026-12-27.jsonl` | 222 | Player board for today (the Dabble builder joins on `player` + `team`) |
| `shadow_hist_t60.jsonl` | 32,773 | Stage B rows for the history, with `result` and `void` |
| `postmortem_hist_t60.jsonl` | | Stage E output on the history |
| `shadow_placed_ticket_legs.jsonl` | 11,130 | Stage B rows for placed ticket-legs, Dec 1 to 26 |
| `shadow_tickets_placed.jsonl` | 294 | Stage D rows for those tickets |
| `tests/fixture_inputs.jsonl` | 33 | Hand-built status inputs, one named `case` per row |
| `tests/fixture_inputs_a2.jsonl` | 33 | Stage A2 output for them |
| `tests/fixture_expected_status.jsonl` | 32 | Stage B output (the soccer row is dropped) |
| `tests/fixture_ticket_inputs.jsonl`, `tests/fixture_ticket_inputs_a2.jsonl` | 41 | Inputs for five tickets |
| `tests/fixture_ticket_legs.jsonl` | 41 | Stage B rows for the five tickets |
| `tests/fixture_expected_tickets.jsonl` | 5 | Stage D output |
| `tests/fixture_board_inputs.jsonl`, `tests/fixture_board_inputs_a2.jsonl`, `tests/fixture_board_status.jsonl` | 7 | Board fixture inputs and their stage B rows |
| `tests/fixture_expected_boards.jsonl` | 10 | Six sport-board rows then four player-board rows |
| `cla272_source_status.py` | | Python port of every stage (not executed) |
| `test_cla272_source_status.py` | | unittest parity file (not executed) |

## Status-input contract (input to stage A2 and stage B)

One JSON object per leg decision:

| Field | Type | Meaning |
|---|---|---|
| `leg`, `tk`, `sd`, `s` | string | `ticker:side`, ticker, side (`yes` / `no`), sport (`cbb` and `cfb` are accepted aliases) |
| `tip`, `asof` | epoch seconds | Scheduled start (null if unknown) and decision time |
| `cur`, `prev` | object or null | Latest and second-latest tracker row at or before `asof`: `{t, a, b, cp, mp, mg, inj}` (change time, ask, bid, calibrated p, model p, model stamp, injury label) |
| `look` | epoch seconds or null | Latest logger run at or before `asof` that covered the sport |
| `live_p`, `live_label` | number or null, bool | A live probability, or a ticket tag that marks the leg as an in-play purchase |
| `tag`, `ask_paid` | string, number | Ticket tag and price paid (ticket-legs only) |
| `ticket`, `venue`, `n`, `stake`, `price`, `y` | optional | Ticket id, `kalshi` or `dabble`, declared leg count, dollars staked, combo price, graded result 1 / 0 |
| `player`, `team`, `d`, `void` | optional | Names for the player board, slate date override, void marker |
| `pinj` | object or null | Added by stage A2: `{label, t}` |

Tickers must have four dash-separated segments for player props (series, game, player, line); three-segment tickers are spreads, totals or moneylines. `*PROT` tickers map to the same player key as the standard series.

## Running a stage inline

`jq -f` is refused, so paste the file body between single quotes. The bodies contain no single quote.

```
grep -h -E "26DEC27|26DEC28" research/forward_tracker/log.jsonl | jq -c '<stage_a_normalise.jq>' > S/stage_a_quotes_<date>.jsonl
cat research/forward_tracker/runs.jsonl S/stage_a_quotes_<date>.jsonl | jq -c -n '<stage_a1_asof_inputs.jq>' > S/in_today_<date>.jsonl
jq -s -c '<stage_a2_player_label.jq>' S/in_today_<date>.jsonl > S/in2_today_<date>.jsonl
jq -c '<stage_b_status.jq>' S/in2_today_<date>.jsonl > S/shadow_source_status_<date>.jsonl
jq -s -c '<stage_c_sport_board.jq>' S/shadow_source_status_<date>.jsonl > S/source_board_<date>.jsonl
jq -s -c '<stage_c_player_board.jq>' S/shadow_source_status_<date>.jsonl > S/player_board_<date>.jsonl
jq -s -c '<stage_d_ticket.jq>' S/shadow_placed_ticket_legs.jsonl > S/shadow_tickets_placed.jsonl
jq -s -c '<stage_e_postmortem.jq>' S/shadow_hist_t60.jsonl > S/postmortem_hist_t60.jsonl
```

History and placed builds:

```
cat research/forward_tracker/runs.jsonl S182/legs.jsonl S185/panel26.jsonl S182/q.jsonl | jq -c -n '<build_hist_t60.jq>' > S/in_hist_t60.jsonl
jq -s -c '<stage_a2_player_label.jq>' S/in_hist_t60.jsonl > S/in2_hist_t60.jsonl
jq -c '(<adapter_hist.jq>) | <stage_b_status.jq>' S/in2_hist_t60.jsonl > S/shadow_hist_t60.jsonl
cat research/forward_tracker/runs.jsonl S185/placed.jsonl S182/q.jsonl | jq -c -n '<build_placed_ticket_legs.jq>' > S/in_placed_ticket_legs.jsonl
```

With Python (once it has been run and the tests pass): `python3 cla272_source_status.py --stage b --in S/in2_today_<date>.jsonl --out <file>`; stages `a`, `a1` (`--in runs.jsonl stage_a.jsonl --asof <ISO time>`), `a2`, `b` (`--history` applies the adapter), `c_sport`, `c_player`, `d`, `e`.

## Notes for whoever runs the port

- jq `round` is half away from zero; the port uses `jq_round`, never Python `round`.
- jq `//` keeps 0 and replaces only null and false. So `result` keeps a 0 and `void` turns false into null.
- jq `max_by` returns the last of tied maxima; the roll-up and the ticket verdict follow that.
- `group_by` sorts by key with null first; the port sorts the same way and keeps input order inside a group.
- The dispatch in the two build programs relies on field names: `run_at` marks a logger run, `y` a `panel26` row, `nall` a `legs.jsonl` row, `pts` a placed row; anything else is a quote row.
- The void table inside stage B is fitted on Dec 3 to 25, so `void_p` on history rows up to Dec 25 is in-sample and must not be scored there.

## Analysis programs

All ran as inline single-line `jq -s -c` on the shadow files in this folder. Report section in brackets.

**Hit rate, gap, Brier, void rate by status and flag [5.1, 5.2]:** `stage_e_postmortem.jq` on `shadow_hist_t60.jsonl`, output `postmortem_hist_t60.jsonl`. Scope is `band|sport` with band `ALL` or `HI` (mid 0.90+). Gap and its date-clustered standard error are in percentage points.

**Walk-forward shifted mid [5.3]** on `shadow_hist_t60.jsonl`:

```
def clip: if . < 0.005 then 0.005 elif . > 0.995 then 0.995 else . end; def ck($f): if $f == "status" then .status elif $f == "POOLED" then "all" else ((((.flags + .telemetry)|index($f)) != null) | tostring) end; def sm: (group_by(.d) | map({n: length, s: (map(.l1 - .l0)|add)})) as $g | ($g|map(.n)|add) as $N | (($g|map(.s)|add)/$N) as $e | ($g|length) as $D | {n:$N, D:$D, b0: ((map(.l0)|add/length)*100000|round/100000), b1: ((map(.l1)|add/length)*100000|round/100000), dif_e5: ($e*100000|round), se_e5: (((($g | map((.s - $e * .n) | . * .) | add) * $D / ($D - 1)) | sqrt) / $N * 100000|round)}; ["status","POOLED","LOOK_STALE_90M","VOID_RISK_INJ","QUOTE_SETTLING","QUOTE_WIDE_5C","MODEL_STALE_6H","QUOTE_UNCHANGED_90M"] as $F | ("HI","ALL") as $band | ([.[] | select(.result != null and .p_ref != null and (if $band == "HI" then .p_ref >= 0.9 else true end))] | group_by(.slate)) as $G | (reduce range(0; $G|length) as $i ({acc:{}, out:[]}; .acc as $A | (if $i >= 5 then .out += [ $G[$i][] as $r | $F[] as $f | ($f + "|" + $r.sport + "|" + ($r|ck($f))) as $k | ($A[$k] // {s:0,n:0}) as $c | (($r.p_ref + ($c.s / ($c.n + 200)))|clip) as $p | {f:$f, d:$r.slate, sport:$r.sport, l0: (($r.result - $r.p_ref)|.*.), l1: (($r.result - $p)|.*.)} ] else . end) | reduce ($G[$i][]) as $r (.; reduce $F[] as $f (.; ($f + "|" + $r.sport + "|" + ($r|ck($f))) as $k | .acc[$k] = {s: ((.acc[$k].s // 0) + $r.result - $r.p_ref), n: ((.acc[$k].n // 0) + 1)})))) as $st | ($st.out | group_by(.f)[] | ({band:$band, f: .[0].f, sport:"all"} + sm)), ($st.out | map(select(.f == "status" or .f == "VOID_RISK_INJ")) | group_by([.f,.sport])[] | ({band:$band, f: .[0].f, sport: .[0].sport} + sm))
```

`dif_e5` is (shifted − raw mid) Brier × 10⁵; positive is worse than the mid. The first five dates only train.

**Void rate by label and walk-forward void Brier [5.4]** on `in2_hist_t60.jsonl` (NBA rows with a `pinj` label and a result of yes, no or scalar). Rows are reduced to `{d, pg, c: .pinj.label, v}` and, for the player-game unit, grouped by `pg` with `v = max`. The walk-forward function:

```
def wfv: group_by(.d) as $G | (reduce range(0; $G|length) as $i ({A:{}, T:{s:0,n:0}, out:[]}; .A as $A | .T as $T | (if $i >= 5 and $T.n > 0 then .out += [ $G[$i][] as $r | ($T.s / $T.n) as $base | ($A[$r.c] // {s:0,n:0}) as $c | (($c.s + 20 * $base) / ($c.n + 20)) as $p | {d:$r.d, c:$r.c, v:$r.v, p:$p, l0: (($r.v - $base)|.*.), l1: (($r.v - $p)|.*.)} ] else . end) | reduce ($G[$i][]) as $r (.; .A[$r.c] = {s: ((.A[$r.c].s // 0) + $r.v), n: ((.A[$r.c].n // 0) + 1)} | .T = {s: (.T.s + $r.v), n: (.T.n + 1)}))) as $st | $st.out
```

followed by the same date-clustered summary as `sm`. The frozen table in stage B is the final state of `A` and `T` with the same estimator. The three-hour count uses `in_hist_t180_nba.jsonl` (NBA legs with the row in force at tip − 180 min) and the stage A2 roll-up.

**Placed legs by phase [5.5]** on `shadow_placed_ticket_legs.jsonl`: filter the group first (`status == "RED"`, or `phase == "tipping"`, and so on), then `group_by([.leg, .slate]) | map(min_by(.asof_utc))`, then hit rate over all rows and `result − ask_paid` with a date-clustered error over rows that have an ask.

**Ticket dollars [5.6, 5.7]** on `shadow_tickets_placed.jsonl`: group by `n_red > 0`, by period of `slate`, and by `audit_check`; sum `placed_stake_usd`; count `won == true`; "complete" means `n_legs == n_legs_declared`. The *PROT counts by leg date come from `shadow_placed_ticket_legs.jsonl` rows with `cls == "floor"`.

**No-void arithmetic [6]:** product of `1 − void_p` over distinct players, for example 0.9901^16 = 0.853 and 0.7244 × 0.9901^15 = 0.624.

### Check values

- `shadow_hist_t60.jsonl`: 32,773 rows; GREEN 29,719, AMBER 3,054; `VOID_RISK_INJ` 523; 31,060 graded rows with a mid; 389 voids.
- Walk-forward, mid 0.90+: 7,678 test legs on 17 dates, raw-mid Brier 0.05483.
- Void, player-games Dec 3–25: listed 17 of 47, unlisted 13 of 1,334; walk-forward 1,134 test player-games, Brier 0.02074 base against 0.01814.
- `shadow_placed_ticket_legs.jsonl`: 11,130 rows, 294 tickets, 750 RED ticket-legs in 45 tickets ($140.92).
- `shadow_source_status_2026-12-27.jsonl`: 1,310 rows (NBA 1,201, NHL 109), 20 AMBER, as-of 2026-12-27T17:22:00Z.

### Traps met in this run

- Counting by ticket date and by leg date gives 303 and 268 non-PROT YES-prop ticket-legs for Dec 25–26.
- 57 tickets lack some leg rows; one of them looks like a winner on 2 of 19 legs. Use complete tickets for win counts.
- `results.jsonl` had no Dec 26 ticker when this ran, so the void tests end on Dec 25 and Dec 26 hit-or-miss comes from `CLA-185_scripts/panel26.jsonl`.
- The injury label is not part of the tracker's change test, so read it through stage A2, never from a leg's own last row.
- Set the as-of constant from `date`, not from an estimate; an earlier build in this run carried an as-of eight minutes in the future and was redone.
