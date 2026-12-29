# CLA-114 reproduction notes

Run from the repo root. Read-only on `data/`, `research/forward_tracker/`, `research/availability/`,
`research/loss_autopsy/` and other reports' extracts; writes only into this folder. No SQLite, no network.
Every command was run by hand on 2026-12-26 (20:51–21:20 PT). Python and DuckDB are refused in this runner, so
all numbers come from single-line `jq` programs. `injury_timing_gate_proto.py` was written but **never executed**.

`OUT=research/claude_architect/reports/CLA-114_scripts` below stands for the literal path (shell variables are refused).
`A`, `B`, `C` are `../CLA-091_scripts/inj_a.jsonl`, `inj_b.jsonl`, `inj_c.jsonl` (ESPN NBA status rows, 230 snapshots,
Nov 25 – Dec 26). `PG2` is `../CLA-058_scripts/pg2.jsonl` (player-game rows with `b10`, `gap`, `min`, tip `ts`).

## Files

| File | Rows | What it is |
|---|---|---|
| `ft.jsonl` | 97,445 | Slim tracker quotes, NBA props (85,709) and NHL points (11,736): `s, m, thr, pl, tm, g, gm, tip, tk, sd, a, b, t, mg, inj, pmn, cp, mp`. `t` = `logged_at`, `mg` = `model_generated`, both epoch seconds; `inj` = the tracker's own injury label; `pmn` = projected minutes |
| `ev.jsonl` | 1,878 | ESPN status events between consecutive snapshots: `ty` (`new`, `chg`, `upd`, `clr`), `fr`, `to` (state = `status/fantasy tag`), `d` (ESPN item stamp, epoch; null for `clr`), `tprev`, `tseen` (bracketing snapshot times), `id, nm, t`, next game `g`, `tip`, and that game's `b10, min, gap, n` for the player |
| `official_rows.jsonl` | 21,655 | Player lines from 270 official NBA report editions (Dec 21–26): `ed` (edition epoch, ET converted), `nm` (letters-only lower case), `st`, `gl` (G League / two-way) |
| `off_ev.jsonl` | 548 | Status changes between consecutive official editions: `ty, fr, to, nm, ed, edprev, gl` |
| `sb_lines.jsonl` | 392 | DraftKings spread and total from 75 ESPN scoreboard captures (Dec 21–26): `tc` capture epoch, `tip`, `sn`, `det`, `ou` |
| `rx.jsonl` | 14,421 | One row per (event, Kalshi leg): last quote before the event reference time (`m0, a0, t0, mg0, cp0, pmn0, inj0`), the one before it (`mm1, tm1`), first and last pregame quote after it (`m1…`, `mL…`), `npost`, `rel` (`own`, `team`, `opp`), event fields prefixed `e`, `cls` (`OUT`, `DTD_NEW`, `CLR`) |
| `avail_h.jsonl` | 4,913 | Player-games with `b10 >= 15`: `h` = status class (`OUT`, `DTD`, `NL`, or null without coverage) at 360, 180, 90, 60, 30 minutes before tip, `a` = age in minutes of the snapshot used, `sit`, `gap` |
| `placed.jsonl` | 2,600 | Placed NBA ticket-legs (from `research/loss_autopsy/legs_all.jsonl`, rows with a full placement timestamp and a game in `PG2`): `lead` minutes to tip, `snap_age`, own-player events after placement, teammate S1 events after / within 60 min before / earlier, `res`, `hit`, `ask` |
| `injury_timing_gate_proto.py` | – | Untested prototype: event differ, `timing_gate`, shadow row, DuckDB sharp-book replay |

## Traps met in this run

- The CLA-091 status rows carry a field named `ty` (injury type). Any program that mixes them with `ev.jsonl` must
  branch on `has("tseen")` / `has("rd")`, not on `.ty != null`. A first version of `placed.jsonl` swallowed status rows
  as events and reported a snapshot age of days; the saved file is the corrected one.
- 618 NBA rows of `legs_all.jsonl` have a date-only `placed`; they are excluded.
- The tracker logs only legs that pass its own filters at each slot and stops listing a player within 15 minutes of an
  Out stamp, so own-player price moves in `rx.jsonl` are selected. Use GH-021 for own-player price reaction.
- `ask` is missing (0) on some ledger rows; hit-minus-ask tables keep `ask > 0` and drop voids.

## Programs (single line each; `…` marks nothing: they are complete)

**P1 `ft.jsonl`**

```
grep -h -v '"sport":"ncaab"' research/forward_tracker/log.jsonl | jq -c -R 'def e8: (.[0:19] + "Z" | fromdateiso8601) + 28800; fromjson? | {s: .sport, m: .market, thr: .threshold, pl: .player, tm: .team, g: .game_id, gm: .teams, tip: (.tip | e8), tk: .ticker, sd: .side, a: .ask, b: .bid, t: (.logged_at | e8), mg: (if .model_generated then (.model_generated[0:19] + "Z" | fromdateiso8601) else null end), inj: .injury, pmn: (if .proj_min then ((.proj_min * 10 | round) / 10) else null end), cp: .cal_p, mp: .model_p}' > $OUT/ft.jsonl
```

**P2 `ev.jsonl`** (input: `cat A B C PG2`)

```
jq -s -c '(map(select(.s != null))) as $I | (map(select(.b10 != null))) as $P | ($I | map(.ts) | unique) as $S | ($S | to_entries | reduce .[] as $e ({}; .[($e.value|tostring)] = $e.key)) as $IX | ($P | reduce .[] as $r ({}; .[$r.t] += [{g: $r.g, ts: $r.ts}]) | map_values(unique_by(.g) | sort_by(.ts))) as $SCH | ($P | reduce .[] as $r ({}; .[$r.g + "|" + $r.id] = {b10: $r.b10, min: $r.min, gap: $r.gap, n: $r.n})) as $PG | def dn: (.[0:16] + ":00Z" | fromdateiso8601); def stt: (.s + "/" + (.f // "-")); def nxt($t; $x): (($SCH[$t] // []) | map(select(.ts > $x)) | .[0]); $I | group_by(.id) | map((sort_by(.ts) | unique_by(.ts)) as $r | range(0; $r | length) as $k | $r[$k] as $c | ($IX[($c.ts|tostring)]) as $i | (if $k > 0 then $r[$k-1] else null end) as $p | (if $i > 0 then $S[$i-1] else null end) as $tprev | (if $i < (($S|length) - 1) then $S[$i+1] else null end) as $tnext | (if $k < (($r|length) - 1) then $r[$k+1] else null end) as $n | ((if $tprev == null then empty elif ($p == null or $p.ts != $tprev) then {ty: "new", to: ($c|stt), fr: "NL"} elif ($p|stt) != ($c|stt) then {ty: "chg", to: ($c|stt), fr: ($p|stt)} elif $p.d != $c.d then {ty: "upd", to: ($c|stt), fr: ($p|stt)} else empty end) + {d: ($c.d | dn), tprev: $tprev, tseen: $c.ts}, (if $tnext != null and ($n == null or $n.ts != $tnext) then {ty: "clr", to: "NL", fr: ($c|stt), d: null, tprev: $c.ts, tseen: $tnext} else empty end)) | . + {id: $c.id, nm: $c.nm, t: $c.t} | (.d // .tseen) as $ref | nxt(.t; $ref) as $g | . + {g: ($g.g // null), tip: ($g.ts // null)} + (if $g then ($PG[$g.g + "|" + .id] // {}) else {} end)) | .[]' > $OUT/ev.jsonl
```

**"Fresh Out" filter used everywhere** (84 events after de-duplication by player and game):
`.d != null and (.b10 // 0) >= 20 and .min == 0 and .gap == 0 and (.to | startswith("Day-To-Day") | not) and (.fr | startswith("Day-To-Day") or . == "NL") and .d > (.tprev - 900) and (.tip - .d) > 0 and (.tip - .d) <= 108000`, then `sort_by(.d) | unique_by(.id + "|" + .g)`.
Note `min == 0` uses the realised box score, so this filter selects events for measurement; it is not available to a live gate.

**P3 event-time profile** (input: `cat $OUT/ev.jsonl $OUT/ft.jsonl`; report 3.3)

```
jq -n -c 'def nrm: ascii_downcase | gsub("[^a-z]"; ""); def bin: if . < -60 then "a[-120,-60)" elif . < -30 then "b[-60,-30)" elif . < -15 then "c[-30,-15)" elif . < 0 then "d[-15,0)" elif . < 10 then "e[0,10)" elif . < 20 then "f[10,20)" elif . < 30 then "g[20,30)" elif . < 45 then "h[30,45)" elif . < 60 then "i[45,60)" elif . < 120 then "j[60,120)" else "k[120+)" end; def agg: group_by(.bin) | map({k: .[0].bin, nq: length, m: (group_by(.eid) | map((map(.x) | add) / length))} | .m as $m | ($m | length) as $n | (($m | add) / $n) as $mu | {k, nq, nev: $n, mean_c: ($mu * 1000 | round / 10), se_c: (if $n > 1 then ((($m | map((. - $mu) * (. - $mu)) | add) / ($n - 1) / $n | sqrt) * 1000 | round / 10) else null end)}); reduce inputs as $r ({E: [], G: {}}; if $r.ty != null then (if ($r.g != null and $r.d != null and ($r.b10 // 0) >= 20 and $r.min == 0 and $r.gap == 0 and ($r.to | startswith("Day-To-Day") | not) and ($r.fr | startswith("Day-To-Day") or . == "NL") and ($r.d > $r.tprev - 900) and ($r.tip - $r.d) > 0 and ($r.tip - $r.d) <= 108000) then .E += [$r] else . end) elif ($r.s == "nba" and $r.t < $r.tip and $r.a != null and $r.b != null and ($r.a - $r.b) <= 0.1001) then .G[$r.g] += [$r] else . end) | .E |= (sort_by(.d) | unique_by(.id + "|" + .g)) | . as $D | [ $D.E[] as $e | ($D.G[$e.g] // []) | group_by(.tk + ":" + .sd)[] | (sort_by(.t)) as $q | ($q | map(select((.t - $e.d) <= -7200 and (.t - $e.d) >= -43200)) | .[-1]) as $b | select($b != null and $b.tm == $e.t and (($b.pl | nrm) != ($e.nm | nrm))) | (if $b.sd == "yes" then 1 else -1 end) as $sg | $q[] | select(.t > $b.t) | {eid: ($e.id + "|" + $e.g), bin: ((.t - $e.d) / 60 | bin), bin2: ((.t - $e.tseen) / 60 | bin), x: ((((.a + .b) / 2) - (($b.a + $b.b) / 2)) * $sg)} ] | {rel_to_espn_stamp: agg, rel_to_our_capture: (map(.bin = .bin2) | agg)}'
```

Baseline = the leg's last quote between 12 h and 2 h before the stamp; `x` is signed so that positive means
"teammate usage up" (YES mid up, NO mid down); means are over event means, `se_c` is the standard error across events.
The opponent and own-player rows of report table 3.3 come from the same program with the `select` on `$b.tm` replaced by a `rel` label.

**P4 `avail_h.jsonl`** (input: `cat A B C PG2`)

```
jq -s -c '(map(select(.s != null))) as $I | (map(select(.b10 != null))) as $P | ($I | map(.ts) | unique) as $S | ($I | reduce .[] as $r ({}; .[($r.ts|tostring) + "|" + $r.id] = $r.s)) as $IDX | def snap($x): ($S | map(select(. <= $x)) | max); $P | map(select(.b10 >= 15)) | map(. as $r | ([360, 180, 90, 60, 30] | map(. as $h | snap($r.ts - $h * 60) as $sn | if ($sn == null or (($r.ts - $h * 60 - $sn) > 21600)) then [null, null] else [((($IDX[($sn|tostring) + "|" + $r.id]) // "NL") | if (startswith("Out") or startswith("Susp")) then "OUT" elif startswith("Day") then "DTD" else "NL" end), (($r.ts - $h * 60 - $sn) / 60 | round)] end)) as $hh | {g, t, id, nm, ts, b10, gap, min, sit: (if .min == 0 then 1 else 0 end), h: ($hh | map(.[0])), a: ($hh | map(.[1]))}) | .[]' > $OUT/avail_h.jsonl
```

**P5 walk-forward sit model** (input: `$OUT/avail_h.jsonl`; report 3.7)

```
jq -s -c 'def r4: (. * 10000 | round) / 10000; def ep($s): ($s | fromdateiso8601); [{nm: "F1", cut: ep("2026-12-06T08:00:00Z"), fin: ep("2026-12-13T08:00:00Z")}, {nm: "F2", cut: ep("2026-12-13T08:00:00Z"), fin: ep("2026-12-19T08:00:00Z")}, {nm: "F3", cut: ep("2026-12-19T08:00:00Z"), fin: ep("2026-12-26T12:00:00Z")}] as $F | . as $R | [range(0; 5) as $j | ([360, 180, 90, 60, 30][$j]) as $h | ($R | map(select(.h[$j] != null) | . + {k: (.h[$j] + (if .gap == 0 then "|g0" else "|g1+" end))})) as $X | [$F[] as $f | ($X | map(select(.ts < $f.cut))) as $tr | ($X | map(select(.ts >= $f.cut and .ts < $f.fin))) as $te | (if ($tr | length) > 0 then (($tr | map(.sit) | add) / ($tr | length)) else 0.1 end) as $base | ($tr | group_by(.k) | map({key: .[0].k, value: (((map(.sit) | add) + 0.5) / (length + 1))}) | from_entries) as $rt | $te[] | {f: $f.nm, k, g, sit, p: ($rt[.k] // $base), pb: $base}] as $T | {h: $h, n: ($T | length), games: ($T | map(.g) | unique | length), sit: (($T | map(.sit) | add) / ($T | length) | r4), brier: (($T | map((.sit - .p) * (.sit - .p)) | add) / ($T | length) | r4), brier_base: (($T | map((.sit - .pb) * (.sit - .pb)) | add) / ($T | length) | r4), byfold: ($T | group_by(.f) | map({f: .[0].f, n: length, b: ((map((.sit - .p) * (.sit - .p)) | add) / length | r4), bb: ((map((.sit - .pb) * (.sit - .pb)) | add) / length | r4)})), cls: ($T | group_by(.k) | map({k: .[0].k, n: length, pred: ((map(.p) | add) / length | r4), real: ((map(.sit) | add) / length | r4), sat: (map(.sit) | add)}))}] | .[]'
```

The model is the training-fold sit rate of the class (`(sat + 0.5) / (n + 1)`); the baseline is the training-fold overall
rate. The common-coverage variant adds `map(select(.h | all(. != null)))` before `. as $R`.

**P6 pre-news versus last price** (input: `cat ../CLA-090_scripts/legs_fl.jsonl $OUT/rx.jsonl`; report 3.4): keep `rx` rows with
`cls == "OUT" and emin == 0 and egap == 0 and eb10 >= 20 and npost > 0 and sp0 <= 0.1001`, attach `hit` by `tk:sd`,
one row per leg (priority own, team, opp; earliest event), folds by tip date (to Dec 12, Dec 13–18, Dec 21–25), then
per `rel|side`: hit, mean `m0`, `mL`, `aL`, `hit - m0` with a game-clustered error, Brier of `m0` and of `mL`.

**Other passes** (all on the saved files, filters as stated in the report section):

| Report | Input | Pass |
|---|---|---|
| 3.1 capture lag | `ev.jsonl` | `ty != "clr" and d > tprev and (tseen - tprev) <= 5400`: quantiles of `tseen - d`; counts under 5 and 10 minutes against `sum(min(300 or 600 / (tseen - tprev), 1))` |
| 3.1 official vs ESPN | `off_ev.jsonl` + `ev.jsonl` | official rows with `gl == 0 and to == "Out"`; nearest ESPN to-Out event of the same normalised name within 12 h; `lag = (d - ed) / 60` |
| 3.2 arrival times | `ev.jsonl` | fresh Out filter; `(tip - d) / 60` quantiles; counts of `tseen >= tip`, `tip - 1800`, `tip - 3600` |
| 3.5 model age | `ft.jsonl` | NBA rows with `t < tip`, grouped by `(tip - t)`; quantiles of `(t - mg) / 60` |
| 3.5 refresh after news | `rx.jsonl` | `cls == "OUT" and npost > 0 and rel != "opp" and emin == 0 and egap == 0`; share `mg1 < d` by `(t1 - d)`; share `mgL < d`; `pmnL - pmn0` where `mgL >= d` |
| 3.6 placed legs | `placed.jsonl` | `unique_by(tk + sd + placed)`, `lead > 0`; lead buckets; voids; `hit - ask` with day-clustered error on `ask > 0`, non-void |
| 3.8 snapshot age | `avail_h.jsonl` | `gap == 0`, class `NL`: sit rate by `a[j]` bucket; sitters by shown class |
| 3.9 lines | `ev.jsonl` + `sb_lines.jsonl` | fresh Out events from Dec 21; captures of the same `tip` whose `sn` contains the team; offsets `(tc - d) / 60` |
