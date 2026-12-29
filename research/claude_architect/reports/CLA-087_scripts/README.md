# CLA-087 scripts and extracts

Everything was run as single-line inline `jq` on 2026-12-26 (the runner refuses `python3`, `duckdb` and `jq -f`). Paths are relative to the repo root. Nothing here opens a database or the network.

## Files

- `tracked.jsonl` — 16,477 settled tracked leg-sides (NBA and NHL props, Dec 3–25). Fields: `tk` ticker, `side`, `ask`, `bid` (last quote before the start), `cp` calibrated p, `mp` model p, `d` quote date, `series`, `g` event code, `pl` player segment, `rung` (string), `res` market result, `y` 1 when the side won.
- `booster_exposure_engine.py` — prototype of the report's section 5. **Not executed.**

Build of `tracked.jsonl`:

```
jq -s -c '(map(select(.ticker != null)) | reduce .[] as $r ({}; .[$r.ticker] = $r.result)) as $res | map(select(.l != null)) | map((.l|split(":")) as $p | ($p[0]|split("-")) as $s | {tk: $p[0], side: $p[1], ask: .a, bid: .b, cp: .c, mp: .m, d: (.t[0:10]), series: $s[0], g: $s[1], pl: $s[2], rung: ($s[3] // null), res: $res[$p[0]]}) | map(select(.res == "yes" or .res == "no")) | map(. + {y: (if .res == .side then 1 else 0 end)}) | .[]' research/forward_tracker/results.jsonl research/claude_architect/reports/CLA-054_scripts/ft_last_pretip.jsonl > research/claude_architect/reports/CLA-087_scripts/tracked.jsonl
```

## Shared definitions (paste at the start of a program, one line)

Pair statistic with slate-clustered SE. `cl` is the slate key, `grp` the grouping inside a slate, `f` the standardized residual. `within` = pairs in the same group, `across` = pairs in the same slate and different groups.

```
def pc(cl; grp; f): group_by(cl) | map((group_by(grp) | map({s:(map(f)|add), q:(map(f*f)|add), n:length})) as $G | ($G|map(.s)|add) as $S | ($G|map(.n)|add) as $N | {w_c: ($G|map((.s*.s - .q)/2)|add), w_p: ($G|map(.n*(.n-1)/2)|add), a_c: (($S*$S - ($G|map(.q)|add))/2), a_p: ($N*($N-1)/2)}) | . as $R | length as $D | def est(c; p): ($R|map(c)|add) as $C | ($R|map(p)|add) as $P | if $P > 0 then ($C/$P) as $r | {pairs:$P, rho:($r*10000|round/10000), se:(((($R|map((c - $r*p)*(c - $r*p))|add) * (if $D > 1 then $D/($D-1) else 1 end)) | sqrt) / $P *10000|round/10000)} else null end; {clusters:$D, within: est(.w_c; .w_p), across: est(.a_c - .w_c; .a_p - .w_p)};
def zs(f): (map(f)|add/length) as $m | ((map((f-$m)*(f-$m))|add/(length-1))|sqrt) as $sd | map(. + {z: ((f-$m)/$sd)});
def zb(c): (map(select(c))|length) as $b | ($b/length) as $p | map(. + {zb: (((if c then 1 else 0 end) - $p)/(($p*(1-$p))|sqrt))});
```

Trap: without the `if $D > 1` guard the program dies with a divide-by-zero on any cell that has one slate.

## Programs (each is `jq -s -c '<defs> <body>' <file>`)

### Game totals, same slate (report 2.2, 2.3)

- NBA, `CLA-073_scripts/nba27.jsonl`:
  `map(select(.ou != null)) | map({k: ((.d[0:16] + ":00Z") | fromdateiso8601 - 28800 | strftime("%Y-%m-%d")), r: ((.c|map(.sc)|add) - .ou), g: "x"}) | zs(.r) | zb(.r >= 20) | {n: length, cont: pc(.k; .g; .z), tail20: pc(.k; .g; .zb)}`
- NFL, `CLA-073_scripts/nfl.jsonl`: `r = .as + .hs - .tl`; slate `wk = season-week-type` or `.d`; `out = roof is outdoors or open`; region by home team (lists in the report); windy subset `select(.out and .wind >= 15)`; region pairs `pc(.d; .reg; .z)`.
- MLB, `CLA-046_scripts/sbr_clean.jsonl`: `r = .t - .tl`; slate `.d`; tail `r >= 8`; region by home team.
- NHL, `CLA-073_scripts/nhl_ga.jsonl`: `r = .ga_home + .ga_away`, standardized within season (`group_by(.s) | map(... | zs(.r)) | add`); tail `r >= 9`.
- NCAAB, `CLA-044_scripts/analysis_2027.jsonl`: `select(.lined == true and .tot_resid != null)`; slate `.day`; conference pairs `pc(.k; .h_conf; .z)`.
- NCAAF, `CLA-062_scripts/gx.jsonl`: `r = .hs + .as - .t`; slate `.d`; tail `r >= 21`.
- Cross-sport: pass the five files to one `jq -s`, pick rows by a field only that file has (`.prov` NBA, `.hg` NHL, `.tot_resid` NCAAB, `.hab` NCAAF, `.roof` with `.s == 2026` NFL), standardize each sport with `zs`, then `pc(.k; .sp; .z)`; `across` is the cross-sport figure.

### Settled legs (report 2.4)

Placed panel, `CLA-057_scripts/dataset_a_dedup.jsonl`:

```
map(select(.ask != null and .y != null and .ask > 0.03 and .ask < 0.995)) | map(. + {g: (.t|split("-")[1]), band: (if .ask >= 0.95 then 6 elif .ask >= 0.9 then 5 elif .ask >= 0.85 then 4 elif .ask >= 0.8 then 3 elif .ask >= 0.7 then 2 elif .ask >= 0.5 then 1 else 0 end)}) | group_by([.sport,.side,.band]) | map((map(.y)|add/length) as $m | map(. + {z: (if $m > 0 and $m < 1 then (.y - $m)/(($m*(1-$m))|sqrt) else 0 end)})) | add | {n: length, same_sport: [group_by(.sport)[] | {s: .[0].sport, n: length, r: pc(.date; .g; .z)}], pooled_game: pc(.date; .g; .z), cross_sport: pc(.date; .sport; .z), no90: (map(select(.side=="no" and .ask>=0.9)) | {n: length, miss: (map(1 - .y)|add), bysport: [group_by(.sport)[] | {s: .[0].sport, n: length, r: pc(.date; .g; .z)}], pooled_game: pc(.date; .g; .z), xs: pc(.date; .sport; .z)})}
```

Tracked NO ceilings, `tracked.jsonl`:

```
map(select(.side == "no" and .ask != null and .ask >= 0.90 and .ask <= 0.96)) | map(. + {band: (if .ask >= 0.95 then 95 elif .ask >= 0.93 then 93 else 90 end), sp: (if (.series|test("NHL")) then "nhl" else "nba" end)}) | group_by([.series, .band]) | map((map(.y)|add/length) as $m | map(. + {z: ((.y - $m)/(($m*(1-$m))|sqrt))})) | add | {n: length, dates: (map(.d)|unique|length), miss: (map(1 - .y)|add), game: pc(.d; .g; .z), player: pc(.d; .pl; .z), nba_game: (map(select(.sp == "nba")) | pc(.d; .g; .z)), nhl_game: (map(select(.sp == "nhl")) | pc(.d; .g; .z)), xsport: pc(.d; .sp; .z), one_per_player: (group_by([.d, .pl]) | map(max_by(.ask)) | {n: length, r: pc(.d; .g; .z)})}
```

### Switch players or tighten the rung (report 6.2), `tracked.jsonl`

```
map(select(.side == "no" and .ask != null and (.rung|tonumber? // null) != null)) | map(. + {rn: (.rung|tonumber)}) | group_by([.d, .pl, .series]) | map(sort_by(.rn) as $F | ([range(0; $F|length) | select($F[.].ask >= 0.90 and $F[.].ask <= 0.96)] | max) as $i | select($i != null and $i >= 1) | {d: $F[0].d, g: $F[0].g, pl: $F[0].pl, series: $F[0].series, S: {ask: $F[$i].ask, y: $F[$i].y, rn: $F[$i].rn}, T: {ask: $F[$i - 1].ask, y: $F[$i - 1].y, rn: $F[$i - 1].rn}}) | group_by(.d) | map(sort_by([0 - .S.ask, .pl, .series]) as $D | ($D|length) as $n | [range(0; $n) as $i | $D[$i] as $x | (first(range(1; $n) | $D[($i + .) % $n] | select(.g != $x.g and .pl != $x.pl)) // null) as $alt | select($alt != null) | $x + {A: $alt.S}]) | add | {n: length, S_hit: (map(.S.y)|add/length), T_hit: (map(.T.y)|add/length), A_hit: (map(.A.y)|add/length), nest_viol: (map(select(.S.y == 0 and .T.y == 1))|length), tighten_both_miss: (map((1 - .S.y)*(1 - .T.y))|add/length), switch_both_miss: (map((1 - .S.y)*(1 - .A.y))|add/length)}
```

Golden values: n 2,270; S 0.9269; T 0.7630; A 0.9322; nest_viol 0; both-miss 0.0731 against 0.0031.

### Walk-forward replay (report 6.3, 6.4), `tracked.jsonl`

Candidates: one safer rung per (date, player, series). Cell rate from earlier dates only, shrunk to 0.92 with weight 20; `pc = min(ph, ask)`. Five warm-up slates.

```
def build($C; $T; $B): reduce range(0; $T) as $t ({tk: [], pl: {}, gm: {}}; . as $st | (reduce $C[] as $c ({sel: [], g: {}, st: $st}; if (.sel|length) >= $B then . elif .g[$c.g] != null then . elif .st.pl[$c.pl] != null then . elif ((.st.gm[$c.g] // 0) >= 2) then . else (.sel += [$c] | .g[$c.g] = 1 | .st.pl[$c.pl] = 1 | .st.gm[$c.g] = ((.st.gm[$c.g] // 0) + 1)) end)) as $r | ($r.st | .tk += [$r.sel])) | .tk;
def naive($C; $T; $B): (reduce $C[] as $c ({sel: [], g: {}}; if (.sel|length) >= $B or .g[$c.g] != null then . else (.sel += [$c] | .g[$c.g] = 1) end) | .sel) as $s | [range(0; $T) | $s];
```

Body: build `$S` (safer rungs with `cell = series|band`), then for each date after the fifth compute `$pr` from `select(.d < $d)`, attach `ph` and `pc`, sort by `[0 - .pc, .tk]`, and call `build(.C; 3; 4)` and `naive((.C | sort_by([0 - .ask, .tk])); 3; 4)`.

Golden values: 19 dates, first test date 2026-12-08, 14 test slates, 2,441 candidates; engine 39 blocks, 141 rows, 141 distinct legs, 128 hits, 11 broken blocks; baseline 42 blocks, 52 distinct legs, 49 hits, 6 broken blocks in two slates of three; Brier 0.07383 (`pc`) and 0.07366 (ask).

### December ledger audits (report 3), `research/loss_autopsy/legs_all.jsonl`

Keep `result` of `hit` or `miss`. `g = .ticker|split("-")[1]`; `lk = ticker|side`; `fam = game|base market` for team lines (market matches `TOTAL|SPREAD|GAME|ML|MARGIN|1H|1Q`), else `player|base market`; `base = market` with `PROT` removed. Stake = `0 - .ticket_pnl` on tickets with `ticket_won == false` (cash-outs count as wins in this file, so stake is unknown for them).

- NO reuse: `map(select(.side == "no")) | group_by([.slate_date, .lk])`, count distinct `combo`.
- Booster-type row: `(team or side == "no") and not PROT and ask in [0.88, 0.99]`; `same` = other legs on the ticket with the same `g`.
- Golden values: 8,392 rows; 224 tickets; 20 slates; 2,986 NO leg-slates; 1,047 on two or more tickets; 351 missed; 653 breaks; 2,252 families, 212 multi-rung, 927 multi-ticket; 3,578 booster-type rows, 438 independent.
