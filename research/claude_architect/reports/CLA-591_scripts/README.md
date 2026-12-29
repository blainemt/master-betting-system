# CLA-591 scripts: QB off-target × live sharp-market integration

Written 2026-12-28 by Claude Architect worker 8. Python and DuckDB were refused in this runner; every number tagged [M] in the report came from the single-line `jq` programs below, run with full paths. `qb_offtarget_live_gate.py` is a prototype that has **not been executed**.

`R/` = `/workspace/master-betting/research/claude_architect/reports/`, `O/` = `/workspace/master-betting/data/odds_api_historical/nfl_open_afl14/`.

## Inputs (read-only)

- `O/open_*.json` (103 weekly Tuesday 15:00Z snapshots, 2020-09 to 2024-02, plus one 2026-12-22 file) and `O/close_*.json` (518 per-kickoff-slot snapshots, 2020-09 to 2024-02). The Odds API historical featured odds, 10 books incl. Pinnacle. Each file is `{phase, requested_date, rows, timestamp}`; `rows[]` carry `event_id, commence_time, home_team, away_team, bookmaker, book_last_update, market, market_last_update, outcome, point, price`.
- `R/CLA-217_scripts/tgp.jsonl`: as-of expected-starter accuracy bucket per team-game (CLA-217).
- `R/CLA-312_scripts/ctx.json`: `game|team` lookup incl. `ok` (expected starter = listed starter).
- `R/CLA-312_scripts/ql.jsonl`: walk-forward QB passing-yards floor legs (line-agnostic ratio model).
- `R/CLA-312_scripts/fl_all.jsonl`: walk-forward receiver floor legs (CLA-081 M2 model, which uses the closing spread and total).

No SQLite file was opened. No game on or after 2026-12-27 is in any output (the Odds snapshots end 2024-02-11; the single 2026-12-22 open file has no matching close and drops out of the join).

## Outputs

| File | Rows | Content |
|---|---:|---|
| `raw_lines.jsonl` | 139,236 | Home-spread and Over-total rows: `ph, ts, e, ct, h, a, b, m, p, lu` |
| `ev_lines.jsonl` | 1,451 | Per event: latest open and latest close snapshot at or before kickoff; consensus median (`sp_c, tl_c`) and Pinnacle (`sp_p, tl_p, lu_p`) lines, snapshot age, book count |
| `gl.jsonl` | 1,678 | Team-games 2021-2023 joined to `tgp.jsonl`: open/close implied team total (`oi`, `ci`), move `mv`, Pinnacle move `mvp`, total move `tlmv`, close age `cage`, Pinnacle last-update age `plu`, accuracy bucket |
| `glx.jsonl` | 1,678 | `gl` + `ok, py, att, miss, empy` from `ctx.json` |
| `legs_mv.jsonl` | 3,914 | QB floor legs (638) and receiver floor legs at T 0.85 (3,276 rows, 1,919 after one-per-player dedupe) with the move fields |
| `qb_offtarget_live_gate.py` | — | Prototype gate (not run) |

## Programs (exactly as run)

**P1 raw lines**
```
cat O/open_*.json O/close_*.json | jq -c '.rows[] | select((.market == "spreads" and .outcome == .home_team) or (.market == "totals" and .outcome == "Over")) | {ph: .phase, ts: .snapshot_ts, e: .event_id, ct: .commence_time, h: .home_team, a: .away_team, b: .bookmaker, m: .market, p: .point, lu: .market_last_update}' > R/CLA-591_scripts/raw_lines.jsonl
```

**P2 per-event open/close** (date is commence minus 6 h so that late kickoffs keep their US date)
```
jq -s -c 'def med: sort | if length == 0 then null elif length % 2 == 1 then .[(length-1)/2] else (.[length/2-1] + .[length/2]) / 2 end; def ab: {"Arizona Cardinals":"ARI", ... (32 teams + Washington and Oakland variants) ...}[.] // "?"; map(select(.ts <= .ct)) | group_by(.e) | map(. as $rows | ($rows[0]) as $f | {e: $f.e, ct: $f.ct, d: (($f.ct | fromdateiso8601) - 21600 | strftime("%Y-%m-%d")), h: ($f.h|ab), a: ($f.a|ab)} + ([("open","close") as $ph | ($rows | map(select(.ph == $ph))) as $r | if ($r|length) == 0 then {} else ($r | map(.ts) | max) as $t | ($r | map(select(.ts == $t))) as $s | {($ph): {ts: $t, age_min: ((($f.ct|fromdateiso8601) - ($t|fromdateiso8601))/60 | floor), sp_c: ($s|map(select(.m=="spreads").p)|med), tl_c: ($s|map(select(.m=="totals").p)|med), sp_p: ($s|map(select(.m=="spreads" and .b=="pinnacle").p)|first), tl_p: ($s|map(select(.m=="totals" and .b=="pinnacle").p)|first), lu_p: ($s|map(select(.b=="pinnacle").lu)|first), nb: ($s|map(.b)|unique|length)}} end] | add)) | .[]' R/CLA-591_scripts/raw_lines.jsonl > R/CLA-591_scripts/ev_lines.jsonl
```
(The full team map is in the session log; it is the standard nflverse abbreviation set with `LA` for the Rams and `WAS` for all Washington names.)

**P3 join to team-games** (open 2–8 days before kickoff, close at most 30 min before; Odds API home spread is negative for a home favourite, so home ITT = total/2 − spread/2)
```
cat R/CLA-591_scripts/ev_lines.jsonl R/CLA-217_scripts/tgp.jsonl | jq -s -c '(map(select(has("e") and .open != null and .close != null and .open.age_min >= 2880 and .open.age_min <= 11520 and .close.age_min <= 30)) | map({key: (.d+"|"+.h), value: .}) | from_entries) as $ev | map(select(has("eqb"))) | map(. as $t | ($t.g | split("_")) as $p | $ev[$t.d + "|" + $p[3]] as $x | select($x != null and $x.open.sp_c != null and $x.open.tl_c != null and $x.close.sp_c != null and $x.close.tl_c != null) | (if $t.home == 1 then 1 else -1 end) as $sg | ($x.open.tl_c/2 - $sg*$x.open.sp_c/2) as $oi | ($x.close.tl_c/2 - $sg*$x.close.sp_c/2) as $ci | {g: $t.g, s: $t.s, w: $t.w, d: $t.d, tm: $t.tm, home: $t.home, bk: $t.bk, w10: $t.w10, nh: $t.nh, inacc: $t.inacc, ha: $t.ha, itt_nv: $t.itt, oi: $oi, ci: $ci, mv: ($ci - $oi), tlmv: ($x.close.tl_c - $x.open.tl_c), mvp: (...Pinnacle analogue...), cage: $x.close.age_min, plu: (...minutes from Pinnacle market_last_update to kickoff...)}) | .[]' > R/CLA-591_scripts/gl.jsonl
```
Validation: closing ITT agrees with the nflverse closing ITT to a mean absolute 0.12–0.18 points per season.

**P4 context** `cat R/CLA-312_scripts/ctx.json R/CLA-591_scripts/gl.jsonl | jq -c -n 'input as $c | inputs | . + ($c[.g+"|"+.tm] | {ok, py, att, miss, empy})' > R/CLA-591_scripts/glx.jsonl`

**P5 moves by bucket / starter change** (report §3.1)
```
jq -s -c 'def st(f): (map(f)) as $v | ($v|length) as $n | ($v|add/$n) as $m | {n:$n, mean:($m*1000|round/1000), se:((($v|map((.-$m)*(.-$m))|add)/($n-1))/$n|sqrt*1000|round/1000), dn15:(($v|map(select(. <= -1.5))|length)/$n*1000|round/10), up15:(($v|map(select(. >= 1.5))|length)/$n*1000|round/10)}; map(select(.ok != null)) | {all: st(.mv), by_bk: (group_by(.bk)|map({k:.[0].bk} + st(.mv))), w10: (group_by(.w10)|map({k:.[0].w10} + st(.mv))), nh: (group_by(.nh)|map({k:.[0].nh} + st(.mv))), ok: (group_by(.ok)|map({k:.[0].ok} + st(.mv))), ok_pin: (map(select(.mvp!=null))|group_by(.ok)|map({k:.[0].ok} + st(.mvp))), tl_ok: (group_by(.ok)|map({k:.[0].ok} + st(.tlmv)))}' R/CLA-591_scripts/glx.jsonl
```

**P6 legs** (receiver legs at T = 0.85 only; QB legs tagged `fam:"qb"`)
```
cat R/CLA-591_scripts/glx.jsonl R/CLA-312_scripts/ql.jsonl R/CLA-312_scripts/fl_all.jsonl | jq -c -n 'reduce inputs as $r ({g:{}, l:[]}; if ($r|has("oi")) then .g[$r.g+"|"+$r.tm] = $r elif ($r|has("T")) then (if $r.T == 0.85 then .l += [$r + {fam:"recv"}] else . end) else .l += [$r + {fam:"qb", T:0}] end) | .g as $G | .l[] | . as $l | $G[$l.g+"|"+$l.tm] as $x | select($x != null) | {fam, T, g, s, tm, pid, mk, k, p, y, wk:(.s*100 + (.w // (.wk % 100))), bk:$x.bk, w10:$x.w10, nh:$x.nh, ok:$x.ok, mv:$x.mv, mvp:$x.mvp, tlmv:$x.tlmv, ci:$x.ci, oi:$x.oi}' > R/CLA-591_scripts/legs_mv.jsonl
```

**P7 hit − p by move / starter / bucket, team-game clustered SE** (report §3.2) — receiver legs deduped with `group_by(.g+"|"+.tm+"|"+.pid) | map(sort_by(.mk)|last)`; move bins `mv <= -1`, `mv >= 1`, else flat. Program text as in the session; the cluster helper is
`def cl(f): (group_by(.g+"|"+.tm) | map({a:(map(.y - .p)|add), n:length})) as $C | (($C|map(.a)|add)/($C|map(.n)|add)) as $m | {n:..., tg:($C|length), hit, p, d_pp:($m*1000|round/10), se_pp:((($C|map((.a - $m*.n)*(.a - $m*.n))|add)|sqrt)/($C|map(.n)|add)*1000|round/10)}`.

**P8 walk-forward cell recalibration** (train 2022, test 2023; 18 cells = accuracy {inacc, acc, other} × move {dn, flat, up} × `ok`; shrink shift by n/(n+100)).

**P9 offset logistic** `logit(q) = logit(p) + b0 + b1·(ITT − 22)/4`, Newton 12 steps, fitted on one season and scored on the other, once with the close ITT (`ci`) and once with the open ITT (`oi`) (report §3.3).

**P10 starter-change detection and staleness** (report §3.4)
```
jq -s -c '(map(select(.ok != null))) as $A | {ok0_by_season: ..., ok0_absmv_ge1: ..., dn15_precision: ($A|map(select(.mv <= -1.5))|{n:length, ok0:(map(select(.ok==0))|length)}), dn25: ($A|map(select(.mv <= -2.5))|{n:length, ok0:(map(select(.ok==0))|length)}), plu_gt20: ..., cage_dist: ($A|map(.cage)|group_by(.)|map([.[0], length]))}' R/CLA-591_scripts/glx.jsonl
```

## Traps found

- A close snapshot can hold an event under a stale `commence_time`; 14 team-games show a negative or −196 min "age" because rows for one event disagree on kickoff (rescheduled games). Take kickoff from the latest row, not the first.
- Odds API home spread sign is the opposite of nflverse `spread_line` (Odds API: negative = home favourite; nflverse: positive = home favourite).
- Weekly open snapshots also list games several weeks out; restrict "open" to 2–8 days before kickoff or the move is against a months-old number (one 2020 row had a 75-day-old open).
- `ql.jsonl` contains only listed-starter QB legs (`ok` is always 1), so it cannot show the starter-change channel for QB legs; that channel is a void/DNP problem, not a miss problem.
