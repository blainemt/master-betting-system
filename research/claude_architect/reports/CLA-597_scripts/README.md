# CLA-597_scripts — NFL-07 live and sharp-market integration

Report: `../cla-597_live_and_sharp_market_integration_first_read_target_share.md`.
Every statistic was computed with inline `jq`, because Python is refused in the parallel-worker runner.
`first_read_live_gate.py` is an unexecuted port. No SQLite was opened, and no result for a game on or after Dec 27, 2026 was read.
`R` = `research/claude_architect/reports`, `S` = `R/CLA-597_scripts`.

## Files

| File | Rows | Contents |
|---|---|---|
| `jm.jsonl` | 3,842 | WR/TE player-games 2022–23: CLA-318 `pp2.jsonl` joined to CLA-591 `glx.jsonl` on `g|tm`. Fields: `rk8, ts, ays, f80/f85/f90 {mk,r,p,y}, b75/b100/c6 {p,y}, hasf, fvmax, fvs, svmax, mv` (consensus close − open ITT), `mvp` (Pinnacle), `tlmv` (total move), `ci/oi` (close/open ITT), `ok` (expected = listed starter), `cage, plu` |
| `tg.jsonl` | 3,392 | Team-games 2021–26 from `data/raw/nfl_games.csv`: `itt` (home = total/2 + spread_line/2), `qb`, `pqb`, `qbchg` (starter differs from the previous game this season; null in week 1) |
| `jn.jsonl` | 9,363 | All of `pp2.jsonl` (2022–26) joined to `tg`: adds `itt, qbchg, qs8` (starts by today's QB in the team's previous 8 games), `npv` |
| `a1_floor_cells.jsonl` | 102 | Floors × move, Pinnacle move, total move, `ok`, vacancy, rk8 × move, rk8 × `ok`: `[T, cell, n, hit, mean p, resid pp, se pp, z]`, clustered by game |
| `a2_tail_cells.jsonl` | 36 | `b75` YES (p ≥ .30), `b100` YES (p ≥ .15), `c6no` (6+ rec NO, p .30–.60), same columns + product of p |
| `a3_walkforward.jsonl` | 15 | Train 2022 / test 2023 shift fits (shrink n/(n+100)), Brier gain clustered by game |
| `a4_oos_cells.json` | 1 | Pre (2022–23) vs OOS (2024–26) cells on `jn` |
| `a5_oos_brier.jsonl` | 7 | Shift fitted on 2022–23, Brier gain on 2024–26 (shrunk and raw), by season |
| `first_read_live_gate.py` | — | Prototype gate, shadow-row writer (`cla597.nfl07_live.v1`), backtest helpers. **Never executed** |

## Programs as run (absolute paths shortened to R/S)

**P1 `jm.jsonl`**
```
cat R/CLA-591_scripts/glx.jsonl R/CLA-318_scripts/pp2.jsonl | jq -c -n 'reduce inputs as $r ({G:{}, P:[]}; if ($r|has("oi")) then .G[$r.g+"|"+$r.tm] = $r else .P += [$r] end) | .G as $G | .P[] | . as $p | $G[$p.g+"|"+$p.tm] as $x | select($x != null) | {g, s, wk, tm, pid, nm, k, rk, rk8, ts, ays, tssd, f80, f85, f90, b75, b100, c6, hasf, sret, fvmax, fvs, svmax, mv:$x.mv, mvp:$x.mvp, tlmv:$x.tlmv, ci:$x.ci, oi:$x.oi, ok:$x.ok, cage:$x.cage, plu:$x.plu, home:$x.home}' > S/jm.jsonl
```

**P2 `tg.jsonl`.** The column indexes are from the `nfl_games.csv` header: 26 = `spread_line`, 29 = `total_line`, 37/38 = `away/home_qb_id`.
```
grep -E "^20(2[1-6])_" data/raw/nfl_games.csv | jq -R -s -c '[split("\n")[] | select(length>0) | split(",") | select(length >= 39) | {g:.[0], s:(.[1]|tonumber), gt:.[2], w:(.[3]|tonumber), d:.[4], a:.[7], h:.[9], sp:(.[26]|tonumber? // null), tl:(.[29]|tonumber? // null), aq:.[37], hq:.[38]}] | map(. as $x | ({g:$x.g, s:$x.s, w:$x.w, d:$x.d, tm:$x.a, home:0, itt:(if $x.sp != null and $x.tl != null then ($x.tl/2 - $x.sp/2) else null end), qb:$x.aq}, {g:$x.g, s:$x.s, w:$x.w, d:$x.d, tm:$x.h, home:1, itt:(if $x.sp != null and $x.tl != null then ($x.tl/2 + $x.sp/2) else null end), qb:$x.hq})) | group_by(.tm + "|" + (.s|tostring)) | map(sort_by(.w) | . as $a | range(0; length) as $i | $a[$i] + {pqb:(if $i > 0 then $a[$i - 1].qb else null end), qbchg:(if $i > 0 and $a[$i].qb != "" and $a[$i - 1].qb != "" then (if $a[$i].qb != $a[$i - 1].qb then 1 else 0 end) else null end)}) | .[]' > S/tg.jsonl
```
Validation against `glx` (2021–23): ITT within 1 point on 1,673 of 1,678; `ok = 0` & `qbchg = 1` on 154; `ok = 1` & `qbchg = 1` on 36 (starter returns). 2026 has 36 team-games with no line (future games).

**P3 `jn.jsonl`**
```
cat S/tg.jsonl R/CLA-318_scripts/pp2.jsonl | jq -c -n 'reduce inputs as $r ({T:{}, L:{}, P:[]}; if ($r|has("qbchg")) then .T[$r.g+"|"+$r.tm] = $r | .L[$r.tm+"|"+($r.s|tostring)] += [$r] else .P += [$r] end) | . as $D | .P[] | . as $p | $D.T[$p.g+"|"+$p.tm] as $t | select($t != null) | ($D.L[$t.tm+"|"+($t.s|tostring)] | map(select(.w < $t.w)) | sort_by(.w) | .[-8:]) as $pv | {g, s, wk, tm, pid, nm, k, rk8, ts, f80, f85, f90, b75, b100, c6, hasf, fvmax, itt:$t.itt, qbchg:$t.qbchg, qs8:($pv|map(select(.qb == $t.qb))|length), npv:($pv|length)}' > S/jn.jsonl
```

**Shared statistic `st`.** Used in a1, a2 and a4. Legs carry `y` and `p`. The residual is the mean of `y − p`. The clustered SE is `sqrt(C/(C−1) · Σ_g (Σ resid_g − n_g·m)²)/n` over games `g`.
```
def st: length as $n | if $n < 2 then [$n] else ((map(.y - .p)|add)/$n) as $m | (group_by(.g)|map([length, (map(.y - .p)|add)])) as $W | ($W|length) as $C | ((($C/($C - 1)) * ($W|map((.[1] - .[0]*$m)|.*.)|add)|sqrt)/$n) as $se | [$n, hit, meanp, ($m*1000|round/10), ($se*1000|round/10), z] end;
```

**Leg selectors.** These are used in a2, a4 and a5.
- `b75`: `.b75.p >= 0.30` → `{y:.b75.y, p:.b75.p}`
- `b100`: `.b100.p >= 0.15`
- `c6no`: `.c6.p` 0.30–0.60 → `{y:1 − .c6.y, p:1 − .c6.p}`
- floors: `.[T]` → `{y:.[T].y, p:.[T].p}`

**Flags.**
- `V` = `.qbchg == 1 or .itt <= 19`
- `bkup` = `.npv >= 3 and .qs8 <= 2`
- `fvr23` = `.hasf and .fvmax >= 0.10 and .rk8 >= 2`
- Move buckets: dn ≤ −1, up ≥ 1, flat otherwise; dn15 ≤ −1.5

**a3 / a5 Brier.**
- shift = mean(y − p) on flagged train legs × n/(n+100) (raw = unshrunk)
- `q = clip(p + shift, .001, .999)` on flagged test legs, otherwise `q = p`
- `d = (p − y)² − (q − y)²`, mean and SE clustered by game
- a3: train `s == 2022`, test `s == 2023`
- a5: train `s <= 2023`, test `s >= 2024`

**Priced check (report §3.5).** The program streams `tg.jsonl` and CLA-412 `legs_mech.jsonl` through `jq -s` and joins on `d|cc`, falling back to `cc|wk`. Price is `.a // .m` and `y` is `o == "hit"`. 570 of 570 legs joined.

## Traps

- In jq, `null <= 19` is true. `itt` is null for 36 future 2026 team-games, which are outside `pp2` (it stops at week 16). Guard any reuse on later data.
- `qbchg` counts starter *returns* as changes, and it uses the realised starter (nflverse). The live gate must use the announced starter (`qbchg_live`).
- The Odds API home spread sign is the opposite of nflverse `spread_line`, and nflverse `spread_line` is the home expected margin (CLA-591 trap).
- Cells with every leg hit report a near-zero SE and an absurd z (`ok0_r2` 42/42). Use the product of p instead (0.0070).
