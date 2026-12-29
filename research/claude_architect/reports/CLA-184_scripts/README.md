# CLA-184 helper files

Support for `../cla-184_walk_forward_validation_current_gaps_from_masterfindings_md.md`.

Every number in the report was computed with inline single-line `jq` (Python and DuckDB were refused in the runner). No SQLite database was opened. `cla184_gap_monitor.py` has **not been executed**; run `python3 -I cla184_gap_monitor.py --selftest` first and expect `PASS`.

No extract files were written. All programs read existing panels:

| Short name | Path (under `research/claude_architect/reports/`) |
|---|---|
| TRK | `CLA-103_scripts/panel_trk.jsonl` (fields `sp, fam, sd, d, a, m, c, y, g`) |
| D26 | `CLA-173_scripts/dec26.jsonl` (fields `t, sd, sp, mk, g, d, a, b, c, y`) |
| TL | `CLA-175_scripts/tl.jsonl` (fields `tk, tag, stake, m, s, a, y, sp, ser, g, d, k, cls`) |
| PLC | `CLA-103_scripts/panel_plc.jsonl` |
| OBS | `CLA-079_scripts/obs.jsonl` |
| NBX | `CLA-053_scripts/nba_panel_box.jsonl` (fields `ticker, side, market, thr, ask, bid, hit, dt, n20, M20, m20, R20, player`) |
| BOX | `CLA-053_scripts/box_rows.jsonl` (fields `g, dte, tm, k, min, pts, reb, ast, tpm`) |
| DAB | `CLA-111_scripts/wf_legs.jsonl` |

Each program must be pasted on one line inside single quotes. Windows: `A` = slate date on or before 2026-12-16, `B` = after.

**The programs below are printed with output fields trimmed for length** (the runs also printed extra groups, counts and labels). The computation is the one that was run, but the trimmed text itself was not re-run, so check the golden values on first use. P10 is a description, not a program.

## Shared definitions

```
def r($k): (. * $k | round) / $k;
def st: length as $n | if $n == 0 then {n: 0} else ((map(.y)|add)/$n) as $h | ((map(.a)|add)/$n) as $a | ($h - $a) as $gap | (group_by(.d) | map({n: length, s: (map(.y - .a)|add)})) as $g | ($g|length) as $D | {n: $n, D: $D, ask: ($a*100|r(100)), hit: ($h*100|r(100)), gap: ($gap*100|r(100)), se: (if $D > 1 then (((($g | map((.s - .n * $gap) | . * .) | add) * $D / ($D - 1)) | sqrt) / $n * 100 | r(100)) else null end)} end;
```

`st` is hit rate against ask with a date-clustered standard error (ratio estimator: `sqrt(D/(D-1) * sum_d (s_d - n_d * gap)^2) / n`). Return after fee is `sum(y - a - 0.07*a*(1-a)) / sum(a + 0.07*a*(1-a))`.

## P1. G1, tracked legs by sport, window and band (`jq -s -c '<P1>' TRK`)

```
map(. + {per: (if .d <= "2026-12-16" then "A" else "B" end), w: ((.a - .m) * 2)}) | [ (group_by([.sp,.per])[] | {k: (.[0].sp + "|" + .[0].per + "|all"), s: st}), (map(select(.a >= 0.9)) | group_by([.sp,.per])[] | {k: (.[0].sp + "|" + .[0].per + "|ask90"), s: st}), (map(select(.a >= 0.9)) | group_by([.sp,.sd,.per])[] | {k: (.[0].sp + "|" + .[0].sd + "|" + .[0].per), s: st}), (map(select(.a >= 0.9)) | group_by([.sp,.fam,.per])[] | {k: (.[0].sp + "|" + .[0].fam + "|" + .[0].per), s: st}) ] | .[]
```

The Dec 26 version runs the same `st` on D26 with `group_by(.g)` in place of `group_by(.d)` and mid `(.a + .b)/2`.

Golden values: `nba|A|ask90` n 2190, ask 93.36, hit 92.24, gap -1.12, se 0.34. `ncaab|B|ask90` n 1463, gap -1.53, se 0.87. `nhl|B|ask90` n 50, hit 98. D26 `nba|ask90` n 318, gap -0.36; `nhl|no|ask90` n 99, gap 3.93.

## P2. G1, walk-forward level shift (`jq -s -c '<P2>' TRK`)

```
map(select(.a >= 0.9)) | group_by(.sp) | map(. as $all | ($all | map(.d) | unique) as $ds | (reduce $ds[] as $d ({}; . + {($d): (($all | map(select(.d < $d))) as $pr | if (($pr|map(.d)|unique|length) >= 5) then (($pr|map(.y - .a)|add)/($pr|length)) else null end)})) as $sh | {sp: .[0].sp, wf: ($all | map(select($sh[.d] != null) | . + {ps: (.a + $sh[.d])}) | group_by(if .d <= "2026-12-16" then "A" else "B" end) | map({n: length, brier_ask: ((map((.a - .y) | . * .)|add)/length|r(100000)), brier_mid: ((map((.m - .y) | . * .)|add)/length|r(100000)), brier_shift: ((map((.ps - .y) | . * .)|add)/length|r(100000))}))})
```

Golden: NBA B 0.06500 / 0.06487 / 0.06504; NCAAB B 0.06161 / 0.06138 / 0.06142.

## P3. G2, probability sources on legs the model rates 90%+ (`jq -s -c '<P3>' TRK`)

```
def dcl($f): length as $n | ((map(.[$f])|add)/$n) as $mu | (group_by(.d) | map({n: length, s: (map(.[$f])|add)})) as $g | ($g|length) as $D | {mu: $mu, se: (if $D > 1 then ((($g | map((.s - .n * $mu) | . * .) | add) * $D / ($D - 1)) | sqrt) / $n else null end)};
def src($f): length as $n | ((map(.y)|add)/$n) as $h | (map(. + {e: (.[$f] - .y), b: ((.[$f] - .y) | . * .), db: (((.[$f] - .y) | . * .) - ((.pm - .y) | . * .))})) as $x | ($x|dcl("e")) as $e | ($x|dcl("db")) as $db | {p: ((map(.[$f])|add)/$n*100|r(100)), gap: ($e.mu*100|r(100)), se: (($e.se // 0)*100|r(100)), brier: (($x|map(.b)|add)/$n|r(100000)), dB_vs_mid: ($db.mu|r(100000)), dB_se: (($db.se // 0)|r(100000)), J16: ((16 * (((map(.[$f]|log)|add)/$n) - ($h|log)))|exp|r(100)), J60: ((60 * (((map(.[$f]|log)|add)/$n) - ($h|log)))|exp|r(100))};
map(select(.c >= 0.9)) | group_by(.sp)[] | . as $all | (.[0].sp) as $sp | ($all | map(.d) | unique) as $ds | (reduce $ds[] as $d ({}; . + {($d): (($all | map(select(.d < $d))) as $pr | if (($pr|map(.d)|unique|length) >= 5) then (($pr|map(.y)|add)/($pr|length)) else null end)})) as $cap | ($all | map(. + {wf: $cap[.d], pc: .c, pa: .a, pm: .m, pflat: 0.945, pcap: ([.c, 0.945]|min), pminm: ([.c,.m]|min), pmina: ([.c,.a]|min), per: (if .d <= "2026-12-16" then "A" else "B" end)})) as $rows | ($rows | group_by(.per)[] | {sp: $sp, per: .[0].per, n: length, hit: ((map(.y)|add)/length*100|r(100)), raw: src("pc"), ask: src("pa"), mid: src("pm"), flat945: src("pflat"), cap945: src("pcap"), min_c_mid: src("pminm"), min_c_ask: src("pmina"), wfflat: (map(select(.wf != null)) | if length > 0 then src("wf") else null end)})
```

`J_k = exp(k * (mean ln p - ln hit))`. Golden (NCAAB B, n 1305, hit 91.19): raw gap 3.63, brier 0.08048, J60 10.1; flat945 gap 3.31, J60 8.51; min_c_ask gap 0.27, J60 1.01; mid brier 0.07609.

The kept/dropped table uses `st`-style groups on `select(.c >= 0.9)` split by `.a >= 0.9`, `.m >= 0.9` and `(.c - .m)` bands. Golden (NCAAB B): kept 1014 legs hit 93.69; dropped 291 legs hit 82.47.

## P4. G2, top 16 one leg per game (`jq -s -c '<P4>' TRK`)

```
def top16($f): (group_by(.d) | map((group_by(.g) | map(max_by(.[$f]))) | sort_by(0 - .[$f]) | .[0:16] | select(length == 16) | {hits: (map(.y)|add)})) | if length == 0 then null else {slates: length, hit: ((map(.hits)|add)/(length*16)*100|r(100)), all16: (map(select(.hits == 16))|length)} end;
map(. + {mn: ([.c,.m]|min), per: (if .d <= "2026-12-16" then "A" else "B" end)}) | group_by(.per)[] | {k: .[0].per, by_raw: top16("c"), by_ask: top16("a"), by_mid: top16("m"), by_min: top16("mn")}
```

Golden (pool): A 12 slates, raw 92.71, ask 97.92; B 6 slates, raw 98.96, ask 97.92, min 93.75.

## P5. G3, posted-multiple control and forward residuals (`jq -s -c '<P5>' OBS`)

```
def pb: if . < 25 then "1_lt25" elif . < 100 then "2_25_100" elif . < 300 then "3_100_300" elif . < 1000 then "4_300_1k" elif . < 3000 then "5_1k_3k" else "6_3k_up" end;
def mean: if length == 0 then null else add / length end;
def dcl: length as $n | ((map(.res)|add)/$n) as $mu | (group_by(.day) | map({n: length, s: (map(.res)|add)})) as $g | ($g|length) as $D | {n: $n, days: $D, mean_resid: ($mu|r(1000)), se: (if $D > 1 then (((($g | map((.s - .n * $mu) | . * .) | add) * $D / ($D - 1)) | sqrt) / $n | r(1000)) else null end)};
map(select(.all_core == true and .A != null and .P != null and .day != null and .src == "fill" and (.in_game != true) and (.n != null))) | map({day, ns: (.sports|length), n, mpg: .max_per_game, post: (1/.A), lk: ((.A/.P)|log), per: (if .day <= "2026-12-16" then "A" else "B" end)} | . + {pb: (.post|pb), nsb: (if .ns >= 3 then "3plus" else (.ns|tostring) end), lgb: (if .n <= 25 then "a_le25" elif .n <= 50 then "b_26_50" else "c_51_up" end), mpb: (if .mpg <= 3 then "a_le3" elif .mpg <= 6 then "b_4_6" else "c_7_up" end)}) | (map(select(.per == "A"))) as $A | (map(select(.per == "B"))) as $B | ($A | group_by(.pb) | map({(.[0].pb): (map(.lk)|mean)}) | add) as $ctl | ($A|map(.lk)|mean) as $g0 | ($A | map(. + {res: (.lk - $ctl[.pb])})) as $Ar | ($B | map(. + {res: (.lk - $ctl[.pb]), res0: (.lk - $g0)})) as $Br | def adj($f): ($Ar | group_by(.[$f]) | map({(.[0][$f]): (map(.res)|mean)}) | add) as $ad | ($Br | map((.res - ($ad[.[$f]] // 0)) | . * .) | mean | sqrt | r(1000)); {ctl: ($ctl|map_values(exp|r(1000))), test_by_sports: ($Br|group_by(.nsb)|map({k: .[0].nsb} + dcl)), test_by_mpg: ($Br|group_by(.mpb)|map({k: .[0].mpb} + dcl)), test_rmse: {global_mean: ($Br|map(.res0 * .res0)|mean|sqrt|r(1000)), posted_bucket: ($Br|map(.res * .res)|mean|sqrt|r(1000)), plus_sports: adj("nsb"), plus_legs: adj("lgb"), plus_mpg: adj("mpb")}}
```

"Keep" is `A / P` (product of leg asks over fill price). Golden: 135 training fills, 99 test fills; test RMSE 0.807 / 0.537 / 0.530 / 0.534 / 0.555; test residual 1 sport 0.269 (se 0.061), 3plus -0.101 (se 0.259).

## P6. Ticket-level expected against realized misses (`jq -s -c '<P6>' TL`)

```
map(select(.y != null)) | group_by(.tk) | map(select(all(.[]; .a != null) and all(.[]; (.sp|tostring|test("^(nba|nfl|nhl|cbb|cfb|mlb|ncaab|ncaaf)")))) | {ld: (map(.d)|max), n: length, pa: (map(.a|log)|add|exp), ea: (map(1 - .a)|add), miss: (map(1 - .y)|add), ns: (map(.sp)|unique|length), stake: .[0].stake}) | map(. + {per: (if .ld <= "2026-11-30" then "0" elif .ld <= "2026-12-16" then "A" else "B" end)}) | group_by(.per) | map({k: .[0].per, tickets: length, mean_legs: ((map(.n)|add)/length|r(10)), exp_miss_at_ask: ((map(.ea)|add)/length|r(100)), mean_miss: ((map(.miss)|add)/length|r(100)), exp_wins_at_ask: (map(.pa)|add|r(100)), wins: (map(select(.miss == 0))|length), le1: (map(select(.miss <= 1))|length), stake: (map(.stake // 0)|add|r(1))})
```

Golden: B 131 tickets, 43 legs, 5.14 expected, 6.21 realized, 2.73 expected wins, 0 wins, 6 at most one miss, $297.

## P7. Placed unique legs by class, band, sport (`jq -s -c '<P7>' TL`)

```
map(select(.a != null and .y != null and (.sp|tostring|test("^(nba|nfl|nhl|cbb|cfb|mlb|ncaab|ncaaf)"))) | . + {key: (.m + ":" + .s + ":" + (.d|tostring)), cl: (.cls|tostring)}) | group_by(.key) | map(.[0]) | map(. + {per: (if .d <= "2026-11-30" then "0" elif .d <= "2026-12-16" then "A" else "B" end)}) | map(select(.a >= 0.9)) | group_by([.cl,.per]) | map({k: (.[0].cl + "|" + .[0].per)} + st)
```

Golden: `PROT_YES|B` n 379, ask 93.53, hit 88.92, se 1.08; `NO_CEIL|B` n 617, gap -0.22. Class labels in TL: `ML, NO_CEIL, PROT_YES, TAIL, YES_PROP`. Protected band table: same rows with `.cl == "PROT_YES" and .d >= "2026-12-17"` grouped by ask band (under 85, 85-89, 90-92, 93-95, 96 up): 195 / 204 / 160 / 128 / 91 legs, hit 71.79 / 83.33 / 86.25 / 84.38 / 100.

## P8. G4, zero-reach NO legs (`cat TL NBX | jq -n -c '<P8>'`)

```
(reduce inputs as $x ({set: {}, rows: []}; if ($x|has("tk")) then (if $x.sp == "nba" and $x.m != null then .set[($x.m + ":" + ($x.s|tostring))] = 1 else . end) else .rows += [$x] end)) as $S | ($S.rows | map(select(.hit != null and .ask != null and .n20 != null and .n20 >= 10 and .ask >= 0.8) | {d: .dt, a: .ask, y: .hit, side, mk: .market, pl: (if $S.set[(.ticker + ":" + .side)] then 1 else 0 end), z0: (if .side == "no" then (if .M20 < .thr then 1 else 0 end) else (if .m20 >= .thr then 1 else 0 end) end), per: (if .dt <= "2026-12-16" then "A" else "B" end)})) as $R | [ $R | group_by(.per)[] | {per: .[0].per, no_miss0: (map(select(.side == "no" and .z0 == 1))|st), no_miss0_placed: (map(select(.side == "no" and .z0 == 1 and .pl == 1))|st), no_other: (map(select(.side == "no" and .z0 == 0))|st), no_miss0_nonpts_le94: (map(select(.side == "no" and .z0 == 1 and .mk != "player_points" and .a <= 0.94))|st), no_miss0_90: (map(select(.side == "no" and .z0 == 1 and .a >= 0.9))|st), no_other_90: (map(select(.side == "no" and .z0 == 0 and .a >= 0.9))|st)} ]
```

`M20 < thr` equals `R20 == 0` on all 8,277 rows. Golden: A no_miss0 n 689, gap -1.02; B n 438, gap 2.02, se 1.24; B nonpts_le94 n 171, gap 4.61.

Date-weighted contrast at 90c+: per date `c = gap(z0=1) - gap(z0=0)`, weight `n1*n0/(n1+n0)`, standard error `sqrt(D/(D-1) * sum (w*(c-mu))^2) / sum w`. Golden: 17 dates to Dec 25, 2.08 (se 0.88), 13 positive; 18 dates with Dec 26, 1.59 (se 0.95).

## P9. Dec 26 zero-reach rebuild (`cat BOX NBX D26 | jq -n -c '<P9>'`)

```
def nk: ascii_downcase | gsub("[^a-z]"; "");
def stat($mk): if $mk == "player_points" then .pts elif $mk == "player_rebounds" then .reb elif $mk == "player_assists" then .ast else .tpm end;
(reduce inputs as $x ({box: {}, mp: {}, pan: [], legs: []}; if ($x|has("k")) then .box[($x.k|nk)] += [$x] elif ($x|has("ticker")) then (.mp[($x.ticker|split("-")|.[2])] = ($x.player|nk)) | .pan += [$x] else .legs += [$x] end)) as $S | def l20($name; $cut; $mk): (($S.box[$name] // []) | map(select(.dte < $cut and ((.min // 0) > 0))) | sort_by(.dte) | .[-20:] | map(stat($mk))); $S.legs | map(select(.sp == "nba" and .a != null and .y != null and .a >= 0.8) | (.t|split("-")) as $p | ($S.mp[$p[2]]) as $name | (if $name then l20($name; "2026-12-26T12:00Z"; .mk) else [] end) as $l | {g, a, y, sd, mk, n20: ($l|length), thr: ($p[3]|tonumber), M: ($l|max), m: ($l|min)} | . + {z0: (if .n20 >= 10 then (if .sd == "no" then (if .M < .thr then 1 else 0 end) else (if .m >= .thr then 1 else 0 end) end) else null end)})
```

The player code is the third dash-separated part of the ticker and the rung is the fourth. The ticker-to-name map comes from NBX, so a player with no tracked leg on Dec 3-25 is unmapped (74 of 665 legs). Validation against stored fields on NBX: last-20 maximum matches on 13,205 of 13,215 rows; the game count `n20` matches on 11,482 (the stored count treats some zero-minute rows differently). Golden: NO zero-reach at 90c+ n 61, hit 91.8, ask 95.07; other NO at 90c+ n 132, hit 95.45, ask 93.2.

## P10. Dabble (`jq -s -c '<P10>' DAB`)

Group graded legs by `date <= "2026-11-14"`; for each of `pm` (raw model), `pe` (builder estimate), `q` (Dabble no-vig), `p` (walk-forward engine) report mean, hit, Brier and J16 on legs where the field is non-null; repeat on legs with both `pm` and `q`. Golden: later window, both present, n 386, Brier 0.2159 (model) against 0.2128 (Dabble no-vig).

## Traps met in this run

- TRK holds only quotes 5c wide or tighter, so a width filter changes nothing; do not report "tight" and "all" as two results.
- A group with no qualifying slate makes `add / length` divide null by zero; guard with `if length == 0`.
- In OBS the unfilled quotes sit almost entirely before Dec 17 and at high posted multiples. Medians over fills and quotes together are not comparable across windows; use `src == "fill"`.
- The 90%+ label means two different sets: legs the model rates 90%+ and legs priced 90c+. In NCAAB 22% of the first set is not in the second, and that 22% hits about 80%.
- `grep` with backticks in the pattern inside a compound command was refused; run it alone or use `sed -n`.
