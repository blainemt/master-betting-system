# CLA-940 scripts: walk-forward validation, pass 4, "By series, Dec 26 (tight liquidity)"

Claude Architect worker 3, 2026-12-30, from 6:09 AM PT. Research and shadow only.

- Every number came from inline single-line `jq` programs (below). `cla940_series_supply_shadow.py` is **not executed**: `python3 -c` needed approval in this runner.
- No SQLite database, `-wal`/`-shm` file, parquet file or protected app was opened. No network call, order or RFQ. No production file edited, no daemon touched, no git command.
- **Holdout:** `J` holds only tracker legs with game dates Dec 3–26. `P` holds pool quotes through Dec 29; programs P1 and P2 read bid, ask, start time and phase from it and count pre-game quotes. No outcome for a Dec 27+ game was read.

Paths (type them in full when pasting):

- `J` = `/workspace/master-betting/research/claude_architect/reports/CLA-638_scripts/j638.jsonl` (32,368 graded tracker legs; fields used: `l d se sd sp g y a b mid w qc ld aE midE qcE ldE`)
- `P` = `/workspace/master-betting/research/claude_architect/reports/CLA-883_scripts/s1_pool_legs215.jsonl` (215 flattened pool builds)
- `S` = `/workspace/master-betting/research/claude_architect/reports/CLA-940_scripts`
- `F` = `S/f940.jsonl`

If `J` or `P` has been removed, rebuild `J` with the CLA-638 README and `P` with the CLA-883 README.

## Files

| File | Rows | What |
|---|---:|---|
| `f940.jsonl` | 21,122 | In-band or empty-book legs with `di` (date index), `q` (as-of series width P90, P95, learned cap `lc`, earlier leg count `n`), `gs` and `sdy` ([in-band, tight] counts at T−3h for the game × series and the series-day) |
| `a4_supply_wf.json` | | Supply walk-forward by series and floor (A4) |
| `a5_persistence.json` | | T−3h to last-quote transitions (A5) |
| `shadow_cla940_series_supply.jsonl` | 121 (72 NBA/NHL + 49 NCAAB), slates Dec 6–26 | Shadow rows `cla940.series_supply.v1` (SH) |
| `cla940_series_supply_shadow.py` | | Unexecuted port |
| `multiple_testing_ledger.jsonl` | 8 families | Cells examined |

## Shared definitions

`cell(f)`: n, games, hit, mean of `f`, gap = mean of `y − f` in pp, z with a game-clustered SE (`group_by(.g)`, sum of centred residuals per game, root of the sum of squares over n). `tstat`: mean, and mean over (SD / root n), across slate dates. `grp`: NCAAB or NBA_NHL.

```
def cell(f): length as $n | if $n == 0 then null else ((map(.y - f)|add / $n) as $m | (group_by(.g)|map(map(.y - f - $m)|add)|map(. * .)|add|sqrt / $n) as $se | {n: $n, g: (group_by(.g)|length), hit: ((map(.y)|add / $n) * 1000|round / 10), p: ((map(f)|add / $n) * 1000|round / 10), gap: ($m * 1000|round / 10), z: (if $se > 0 then ($m / $se * 100|round / 100) else null end)}) end;
def grp: (if .sp == "ncaab" then "NCAAB" else "NBA_NHL" end);
```

## Programs

### F1 feature file (J to F)
```
jq -s -c 'def pct($p): sort as $s | if ($s|length) == 0 then null else $s[((($s|length) - 1) * $p)|floor] end; def inb: (.qc == "TIGHT" or .qc == "WIDE_5_7" or .qc == "WIDE_BB"); def inbE: (.qcE == "TIGHT" or .qcE == "WIDE_5_7" or .qcE == "WIDE_BB"); . as $A | ($A|map(.d)|unique) as $D | range(0; $D|length) as $i | $D[$i] as $d | ($A|map(select($d > .d and inb))|group_by(.se)|map(. as $G | {key: .[0].se, value: {n: length, p90: (map(.w)|pct(0.9)), p95: (map(.w)|pct(0.95)), lc: ([1,2,3,4,5,7,99]|map(. as $c | ($G|map(select(($c + 1) > .w))) as $K | select((($K|length) + ($K|length)) > (($G|length) - 1)) | {c: $c, s: (($K|map(.y - .a)|add) / ($K|length))})|max_by(.s)|.c)}})|from_entries) as $Q | ($A|map(select(.d == $d))) as $T | ($T|map(select(inbE))|group_by([.g, .se])|map({key: (.[0].g + "~" + .[0].se), value: [length, (map(select(.qcE == "TIGHT"))|length)]})|from_entries) as $GS | ($T|map(select(inbE))|group_by(.se)|map({key: .[0].se, value: [length, (map(select(.qcE == "TIGHT"))|length)]})|from_entries) as $SD | $T[] | select(inb or .qc == "EMPTY_BOOK") | {l, d, se, sd, sp, g, y, a, mid, w, qc, ld, qcE, ldE, midE, aE, nfl, wmax, di: $i, q: ($Q[.se] // null), gs: ($GS[.g + "~" + .se] // null), sdy: ($SD[.se] // null)}' J > F
```
Check: 21,122 rows; 752 with `q == null` (first date).

### A1 absolute × relative width cells (F)
Prefix with `cell` and `grp`, then:
```
def ac: (if 5 > .w then "A4" elif 8 > .w then "A57" else "A8" end); def rc: (if (.q.p90 + 1) > .w then "R90" elif (.q.p95 + 1) > .w then "R95" else "ROUT" end); map(select(.di > 2 and .q != null and .q.n > 99 and .qc != "EMPTY_BOOK")) | {n: length, caps: (group_by(.se)|map({se: .[0].se, p90: (map(.q.p90)|unique), p95: (map(.q.p95)|unique), lc: (map(.q.lc)|group_by(.)|map([.[0], length]))})), cells: (group_by([grp, ac, rc])|map({k: (.[0]|[grp, ac, rc]), mid: cell(.mid), ask: cell(.a)}))}
```
Check: n 17,958; NBA_NHL A4 R90 9,658 legs, gap to mid +0.4 (z 0.98); NCAAB A8 ROUT 361 legs, +4.1 (z 1.62).

### A2 rule contest at ask 90–98c (F)
Prefix with `cell` and `grp`, then:
```
def tstat: length as $n | (add / $n) as $m | (map(. - $m)|map(. * .)|add / ($n - 1)|sqrt) as $s | {nd: $n, md_pp: ($m * 10000|round / 100), t: (if $s > 0 then ($m / ($s / ($n|sqrt)) * 100|round / 100) else null end)}; def keep($r): (if $r == "U4" then 5 > .w elif $r == "U5" then 6 > .w elif $r == "S90" then (.q.p90 + 1) > .w elif $r == "S95" then (.q.p95 + 1) > .w elif $r == "LC" then ((.q.lc // 4) + 1) > .w else true end); map(select(.di > 2 and .q != null and .q.n > 99 and .qc != "EMPTY_BOOK" and .a > 0.895 and 0.985 > .a)) as $R | ["NBA_NHL","NCAAB"] | map(. as $g | ($R|map(select(grp == $g))) as $G | {g: $g, rules: (["ALL","U4","U5","S90","S95","LC"]|map(. as $r | ($G|map(select(keep($r)))) as $K | {r: $r, mid: ($K|cell(.mid)), ask: ($K|cell(.a)), brier_mid: (($K|map((.y - .mid)|. * .)|add / length) * 100000|round / 100000), paired_vs_U4: ($G|group_by(.di)|map(. as $D | ($D|map(select(keep($r)))) as $ka | ($D|map(select(keep("U4")))) as $kb | select(($ka|length) > 0 and ($kb|length) > 0) | (($ka|map(.y - .a)|add / length) - ($kb|map(.y - .a)|add / length)))|tstat)}))})
```
Check: NBA_NHL U4 4,502 legs hit 92.7; S90 paired +0.02 pp (t 0.25); LC 3,541 legs, −0.08 (t −0.35). NCAAB ALL paired −0.69 (t −1.76).

### A3 liquidity regime (F)
Prefix with `cell` and `grp`, then:
```
def tstat: length as $n | (add / $n) as $m | (map(. - $m)|map(. * .)|add / ($n - 1)|sqrt) as $s | {nd: $n, mean_e5: ($m * 100000|round), t: (if $s > 0 then ($m / ($s / ($n|sqrt)) * 100|round / 100) else null end)}; def si: (if (.qcE == "TIGHT" or .qcE == "WIDE_5_7" or .qcE == "WIDE_BB") then 1 else 0 end); def st: (if .qcE == "TIGHT" then 1 else 0 end); def bk: (.gs as $g | si as $si | st as $st | if $g == null then "NA" elif 3 > ($g[0] - $si) then "NA" else ((($g[1] - $st) / ($g[0] - $si)) as $s | if $s > 0.999 then "ALL" elif $s > 0.7999 then "HI" else "LO" end) end); def sbk: (.sdy as $g | si as $si | st as $st | if $g == null then "NA" elif 20 > ($g[0] - $si) then "NA" else ((($g[1] - $st) / ($g[0] - $si)) as $s | if $s > 0.9499 then "S_HI" elif $s > 0.8499 then "S_MID" else "S_LO" end) end); map(select(.qc != "EMPTY_BOOK") | . + {bk: bk, sbk: sbk, k: (grp + "_" + bk)}) as $R | ($R|map(select(.qc == "TIGHT"))) as $T | {tight_gs: ($T|group_by([grp, .bk])|map({k: (.[0]|[grp, .bk]), mid: cell(.mid), ask: cell(.a)})), tight_gs_90: ($T|map(select(.a > 0.895))|group_by([grp, .bk])|map({k: (.[0]|[grp, .bk]), mid: cell(.mid)})), tight_sd: ($T|group_by([grp, .sbk])|map({k: (.[0]|[grp, .sbk]), mid: cell(.mid)})), wide_gs: ($R|map(select(.qc != "TIGHT"))|group_by([grp, .bk])|map({k: (.[0]|[grp, .bk]), mid: cell(.mid), ask: cell(.a)})), wf_offset_vs_mid: ([range(3; 22) as $i | ($T|map(select($i > .di))|group_by(.k)|map({key: .[0].k, value: ((map(.y - .mid)|add) / (length + 200))})|from_entries) as $O | ($T|map(select(.di == $i))) as $D | select(($D|length) > 0) | ($D|map((.y - .mid) as $e0 | (.mid + ($O[.k] // 0)) as $p1 | (if $p1 > 0.995 then 0.995 else $p1 end) as $p | (((.y - $p)|. * .) - ($e0 * $e0)))|add / length)] | tstat)}
```
Check: NBA_NHL ALL 7,732 legs, −0.1 (z −0.24); HI 1,326, +1.1; walk-forward offset mean −10e-5, t −0.58, 19 dates.

### A4 supply walk-forward (J to S/a4_supply_wf.json)
```
jq -s -c 'def ab: if 0 > . then 0 - . else . end; def r1: (. * 10|round / 10); def wf(f): sort_by(.d) as $S | [range(3; $S|length) as $i | ($S[0:$i]) as $E | $S[$i] as $t | {a: ($t|f), fx: ((($E|map(f)|add) / ($E|map(.gm)|add)) * $t.gm), fl: ((($S[$i - 1]|f) / $S[$i - 1].gm) * $t.gm), fn: ($S[$i - 1]|f), fm: (($E|map(f)|add) / ($E|length))}] | {nd: length, mean: (map(.a)|add / length|r1), mae_rate_x_games: (map((.a - .fx)|ab)|add / length|r1), mae_last_rate_x_games: (map((.a - .fl)|ab)|add / length|r1), mae_last_count: (map((.a - .fn)|ab)|add / length|r1), mae_mean_count: (map((.a - .fm)|ab)|add / length|r1), bias_x: (map(.fx - .a)|add / length|r1)}; group_by([.d, .se]) | map({d: .[0].d, se: .[0].se, gm: (map(.g)|unique|length), t80: (map(select(.qc == "TIGHT"))|length), t90: (map(select(.qc == "TIGHT" and .a > 0.895))|length), t95: (map(select(.qc == "TIGHT" and .a > 0.945))|length)}) | . as $R | {dec26: ($R|map(select(.d == "2026-12-26"))), by_series: ($R|group_by(.se)|map({se: .[0].se, t80: wf(.t80), t90: wf(.t90), t95: wf(.t95), per_game_t90: ((map(.t90)|add) / (map(.gm)|add)|r1)}))}' J > S/a4_supply_wf.json
```
Check: KXNBA3PT t90 mean 69.4, MAE 4.4 / 5.5 / 61.1 / 38.2.

### B2 per-game rates, CV, last fold (J)
```
jq -s -c 'def ab: if 0 > . then 0 - . else . end; def r1: (. * 10|round / 10); def r2: (. * 100|round / 100); group_by([.d, .se]) | map({d: .[0].d, se: .[0].se, gm: (map(.g)|unique|length), t80: (map(select(.qc == "TIGHT"))|length), t90: (map(select(.qc == "TIGHT" and .a > 0.895))|length), t95: (map(select(.qc == "TIGHT" and .a > 0.945))|length), m90: (map(select(.qc == "TIGHT" and .mid > 0.8999))|length)}) | group_by(.se) | map(sort_by(.d) as $S | ($S|length) as $n | ($S|map(.t90 / .gm)) as $r | (($r|add) / $n) as $rm | {se: $S[0].se, nd: $n, games: ($S|map(.gm)|add), rate90_mean: ($rm|r2), rate90_cv: ((($r|map(. - $rm)|map(. * .)|add / ($n - 1)|sqrt) / $rm)|r2), rate80: ((($S|map(.t80)|add) / ($S|map(.gm)|add))|r2), rate95: ((($S|map(.t95)|add) / ($S|map(.gm)|add))|r2), ratem90: ((($S|map(.m90)|add) / ($S|map(.gm)|add))|r2), last: ($S[$n - 1] as $t | ($S[0:($n - 1)]) as $E | {d: $t.d, gm: $t.gm, act80: $t.t80, fx80: (((($E|map(.t80)|add) / ($E|map(.gm)|add)) * $t.gm)|r1), act90: $t.t90, fx90: (((($E|map(.t90)|add) / ($E|map(.gm)|add)) * $t.gm)|r1), act95: $t.t95, fx95: (((($E|map(.t95)|add) / ($E|map(.gm)|add)) * $t.gm)|r1)}), wape90: (([range(3; $n) as $i | ($S[0:$i]) as $E | $S[$i] as $t | [$t.t90, (($t.t90 - ((($E|map(.t90)|add) / ($E|map(.gm)|add)) * $t.gm))|ab)]]) as $X | ((($X|map(.[1])|add) / ($X|map(.[0])|add))|r2))})' J
```
Check: KXNBA3PT rate 9.71 (CV 0.08), Dec 26 act90 82 vs fx90 75.4; KXNHLPTS 98 vs 65.3.

### B3 pooled error share and date-paired t (J)
```
jq -s -c 'def ab: if 0 > . then 0 - . else . end; def tstat: length as $n | (add / $n) as $m | (map(. - $m)|map(. * .)|add / ($n - 1)|sqrt) as $s | {nd: $n, mean: ($m * 100|round / 100), t: (if $s > 0 then ($m / ($s / ($n|sqrt)) * 100|round / 100) else null end)}; map(select(.sp != "ncaab")) | group_by([.d, .se]) | map({d: .[0].d, se: .[0].se, gm: (map(.g)|unique|length), t90: (map(select(.qc == "TIGHT" and .a > 0.895))|length), legs: length}) | group_by(.se) | map(sort_by(.d) as $S | [range(3; $S|length) as $i | ($S[0:$i]) as $E | $S[$i] as $t | {d: $t.d, se: $t.se, a: $t.t90, ex: (($t.t90 - ((($E|map(.t90)|add) / ($E|map(.gm)|add)) * $t.gm))|ab), el: (($t.t90 - (($S[$i - 1].t90 / $S[$i - 1].gm) * $t.gm))|ab), en: (($t.t90 - $S[$i - 1].t90)|ab)}]) | add | . as $X | {rows: ($X|length), tot_actual: ($X|map(.a)|add), wape_rate_x_games: ((($X|map(.ex)|add) / ($X|map(.a)|add)) * 1000|round / 1000), wape_last_rate: ((($X|map(.el)|add) / ($X|map(.a)|add)) * 1000|round / 1000), wape_last_count: ((($X|map(.en)|add) / ($X|map(.a)|add)) * 1000|round / 1000), paired_count_minus_rate: ($X|group_by(.d)|map((map(.en)|add) - (map(.ex)|add))|tstat), paired_lastrate_minus_rate: ($X|group_by(.d)|map((map(.el)|add) - (map(.ex)|add))|tstat)}' J
```
Check: 72 rows, 4,502 legs; error share 0.093 / 0.139 / 0.902; paired t 6.22 and 2.12 over 16 dates.

### A5 persistence (J to S/a5_persistence.json)
Prefix with `cell` (without the empty guard is fine) and `grp`, then:
```
def ec: (if .qcE == null then "NOQ" elif .qcE == "TIGHT" then "TIGHT" elif (.qcE == "WIDE_5_7" or .qcE == "WIDE_BB") then "WIDE" elif .qcE == "OUT_OF_BAND" then "OOB" else "EMPTY" end); def lc: (if .qc == "TIGHT" then "TIGHT" elif (.qc == "WIDE_5_7" or .qc == "WIDE_BB") then "WIDE" elif .qc == "OUT_OF_BAND" then "OOB" else "EMPTY" end); {LtightByE: (map(select(.qc == "TIGHT"))|group_by([grp, ec])|map({k: (.[0]|[grp, ec]), c: cell(.mid)})), EtightByL: (map(select(.qcE == "TIGHT"))|group_by([grp, lc])|map({k: (.[0]|[grp, lc]), cE: cell(.midE), cL: cell(.mid // .a)})), persist: (map(select(.qcE == "TIGHT"))|group_by(.se)|map({se: .[0].se, n: length, stay: ((map(select(.qc == "TIGHT"))|length) / length * 1000|round / 10), wide: ((map(select(.qc == "WIDE_5_7" or .qc == "WIDE_BB"))|length) / length * 1000|round / 10), oob: ((map(select(.qc == "OUT_OF_BAND"))|length) / length * 1000|round / 10)}))}
```
Check: NBA_NHL stayed tight 8,469 legs, +0.2 vs T−3h mid (z 0.45); KXNHLPTS stay 98.2%.

### B1 wide last quotes by T−3h class (J)
Prefix with `cell` (add `dts: (map(.d)|unique|length)` to its object), then:
```
def br(f): ((map((.y - f)|. * .)|add / length) * 100000|round / 100000); def am: (((.a - .aE) * 100|round) as $m | if $m > 1 then "ASK_UP" elif 0 > ($m + 1) then "ASK_DN" else "ASK_FLAT" end); def wk: (if .qc == "WIDE_5_7" then "W5_7" else "W8P" end); map(select((.qc == "WIDE_5_7" or .qc == "WIDE_BB") and .sp != "ncaab")) as $W | {by_w_et: ($W|group_by([wk, (.qcE == "TIGHT")])|map({k: (.[0]|[wk, (.qcE == "TIGHT")]), ask: cell(.a), mid: cell(.mid), b_ask: br(.a), b_mid: br(.mid)})), et_askmove: ($W|map(select(.qcE == "TIGHT"))|group_by(am)|map({k: (.[0]|am), ask: cell(.a), mid: cell(.mid), askE: cell(.aE)})), et_90: ($W|map(select(.qcE == "TIGHT" and .a > 0.895 and 0.985 > .a))|{ask: cell(.a), mid: cell(.mid), b_ask: br(.a), b_mid: br(.mid)}), other_90: ($W|map(select(.qcE != "TIGHT" and .a > 0.895 and 0.985 > .a))|{ask: cell(.a), mid: cell(.mid), b_ask: br(.a), b_mid: br(.mid)}), et_series: ($W|map(select(.qcE == "TIGHT"))|group_by(.se)|map({se: .[0].se, ask: cell(.a)})), et_dates: ($W|map(select(.qcE == "TIGHT"))|group_by(.d)|map([.[0].d, length, (map(.y)|add)])), et_side: ($W|map(select(.qcE == "TIGHT"))|group_by(.sd)|map({sd: .[0].sd, ask: cell(.a), mid: cell(.mid)}))}
```
Check: W5_7 tight-at-T−3h 149 legs, −0.2 vs ask; W8P not tight 127 legs, −9.6 (z −3.10); Dec 23 holds 84 legs, 74 hits; at 90–98c the T−3h-tight wide legs hit 90.2 vs ask 94.1 (102 legs).

### A6 class tables at ask 90–98c, Dec 26 fold, empty books (F)
Prefix with `cell` and `grp`, then:
```
def br(f): ((map((.y - f)|. * .)|add / length) * 100000|round / 100000); def cls: (if .sp == "ncaab" then (if .se == "KXNCAAMBTOTAL" then ("ncaab_total_" + .sd) elif .se == "KXNCAAMBSPREAD" then ("ncaab_spread_" + .sd) else "ncaab_ml" end) elif .sd == "yes" then (.sp + "_yes_floor") else (.sp + "_no_ceiling") end); def wc: (if 5 > .w then "W4" else "W5P" end); map(select(.di > 2 and .qc != "EMPTY_BOOK" and .a > 0.895 and 0.985 > .a)) as $R | {by_cls: ($R|group_by([cls, wc])|map({k: (.[0]|[cls, wc]), mid: cell(.mid), ask: cell(.a), b_mid: br(.mid), b_ask: br(.a)})), band95: ($R|map(select(.a > 0.945 and 5 > .w))|group_by(grp)|map({k: .[0]|grp, mid: cell(.mid), ask: cell(.a)})), dec26: ($R|map(select(.di == 21))|group_by(wc)|map({k: .[0]|wc, mid: cell(.mid), ask: cell(.a)})), dec26_all_band: ([.[]|select(.di == 21 and .qc != "EMPTY_BOOK")]|group_by(wc)|map({k: .[0]|wc, mid: cell(.mid), ask: cell(.a)})), empty: ([.[]|select(.qc == "EMPTY_BOOK")]|group_by(grp)|map({k: .[0]|grp, n: length, hit: ((map(.y)|add / length) * 1000|round / 10), ask: ((map(.a)|add / length) * 1000|round / 10)}))}
```
Check: nba_no_ceiling W4 2,887 legs, 93.1 vs mid 92.7; empty NBA_NHL 96 legs hit 38.5 vs ask 93.0; Dec 26 W4 at 90%+ 393 legs, 94.4 vs mid 92.3.

### P1 pool supply per slate and sport (P; quotes only)
```
jq -s -c '[.[] | .T as $T | .L[] | select(.ph == "pregame" and .st != null and (.st - $T) > 1799 and .sp != "NCAAB") | {T: $T, t, k, sp, gk, a, w, sd}] | group_by(.gk) | map((map(.T)|max) as $m | map(select(.T == $m))) | map({sd: .[0].sd, sp: .[0].sp, gk: .[0].gk, n: length, prot96: (map(select(.k == "prot_prop" and .a > 0.955 and 0.045 > .w))|length), prot96_wide: (map(select(.k == "prot_prop" and .a > 0.955 and .w > 0.045))|length), prot90: (map(select(.k == "prot_prop" and .a > 0.895 and 0.955 > .a and 0.045 > .w))|length), line90: (map(select(.k != "prot_prop" and .k != "moneyline" and .a > 0.895 and 0.985 > .a and 0.045 > .w))|length), line90_wide: (map(select(.k != "prot_prop" and .k != "moneyline" and .a > 0.895 and 0.985 > .a and .w > 0.045))|length)}) | group_by([.sd, .sp]) | map({sd: .[0].sd, sp: .[0].sp, games: length, legs: (map(.n)|add), prot96: (map(.prot96)|add), prot96_wide: (map(.prot96_wide)|add), prot90_95: (map(.prot90)|add), line90: (map(.line90)|add), line90_wide: (map(.line90_wide)|add)})' P
```
Check: Dec 27 NBA 12 games: 17 / 25 / 80 / 34. Dec 26 (22 late builds) and Dec 30 (builds end Dec 29) are printed but not used.

### P2 pool width by series, Dec 27–29 (P; quotes only)
```
jq -s -c 'def pct($p): sort as $s | if ($s|length) == 0 then null else $s[((($s|length) - 1) * $p)|floor] end; [.[] | .T as $T | .L[] | select(.ph == "pregame" and .st != null and (.st - $T) > 1799 and .sp != "NCAAB" and .sd > "2026-12-26" and "2026-12-30" > .sd) | {T: $T, t, k, sp, gk, a, w, sd}] | group_by(.gk) | map((map(.T)|max) as $m | map(select(.T == $m))) | add | map(. + {se: (.t|split("-")[0]), sdx: (.t|split(":")[1]), wc: ((.w * 100)|round)}) | {games: (map(.gk)|unique|length), prot: (map(select(.k == "prot_prop"))|group_by(.se)|map({se: .[0].se, n: length, n96: (map(select(.a > 0.955))|length), t96: (map(select(.a > 0.955 and 5 > .wc))|length), w57_96: (map(select(.a > 0.955 and .wc > 4 and 8 > .wc))|length), w8_96: (map(select(.a > 0.955 and .wc > 7))|length), n90: (map(select(.a > 0.895 and 0.955 > .a))|length), t90: (map(select(.a > 0.895 and 0.955 > .a and 5 > .wc))|length), w50: (map(.wc)|pct(0.5)), w90: (map(.wc)|pct(0.9))})), lines: (map(select(.k != "prot_prop" and .a > 0.895 and 0.985 > .a))|group_by([.se, .sdx])|map({se: .[0].se, sd: .[0].sdx, n: length, tight: (map(select(5 > .wc))|length), w50: (map(.wc)|pct(0.5)), w90: (map(.wc)|pct(0.9))}))}' P
```
Check: 65 games; KXNBAREBPROT 44 quotes at 96c+ (17 tight, 25 at 5–7c, 2 at 8c+); 79 in all (40 / 36 / 3); line legs 153 of 153 tight.

### SH shadow rows (J to S/shadow_cla940_series_supply.jsonl)
```
jq -s -c 'def r1: (. * 10|round / 10); def r3: (. * 1000|round / 1000); group_by([.d, .se]) | map({d: .[0].d, se: .[0].se, gm: (map(.g)|unique|length), t80: (map(select(.qc == "TIGHT"))|length), t90: (map(select(.qc == "TIGHT" and .a > 0.895))|length), t95: (map(select(.qc == "TIGHT" and .a > 0.945))|length)}) | group_by(.se) | map(sort_by(.d) as $S | range(3; $S|length) as $i | ($S[0:$i]) as $E | $S[$i] as $t | ($E|map(.gm)|add) as $G | {schema: "cla940.series_supply.v1", slate_date: $t.d, series: $t.se, games: $t.gm, asof_dates: $i, asof_games: $G, rate80: ((($E|map(.t80)|add) / $G)|r3), rate90: ((($E|map(.t90)|add) / $G)|r3), rate95: ((($E|map(.t95)|add) / $G)|r3), fc80: (((($E|map(.t80)|add) / $G) * $t.gm)|r1), fc90: (((($E|map(.t90)|add) / $G) * $t.gm)|r1), fc95: (((($E|map(.t95)|add) / $G) * $t.gm)|r1), act80: $t.t80, act90: $t.t90, act95: $t.t95, width_cap_c: 4, p_rule: "mid"}) | .[]' J > S/shadow_cla940_series_supply.jsonl
```

### G1 period-market legs with as-of series width percentiles (R to S/g940.jsonl)
`R` = `/workspace/master-betting/research/claude_architect/reports/CLA-939_scripts/per939_raw.jsonl` (83,621 quoted period markets, Nov 6–Dec 26; `b`/`a` are YES bid/ask in dollars, `r` = 1 if settled YES, `ev` = game). The leg is the high-priced side. Runs about 3 minutes; start it in the background.
```
jq -s -c 'def pct($p): sort as $s | if ($s|length) == 0 then null else $s[((($s|length) - 1) * $p)|floor] end; map(select(.b > 0.001 and 0.999 > .a) | ((.a + .b) / 2) as $m | (if $m > 0.4999 then {sd: "yes", a: .a, b: .b, y: .r} else {sd: "no", a: (1 - .b), b: (1 - .a), y: (1 - .r)} end) as $L | {se: (.sp + .per + .mt), sp, mt, per, g: .ev, d, sd: $L.sd, a: $L.a, b: $L.b, y: $L.y, mid: (($L.a + $L.b) / 2), w: ((($L.a - $L.b) * 100)|round)} | select(.a > 0.795 and 0.985 > .a)) as $A | ($A|map(.d)|unique) as $D | range(0; $D|length) as $i | $D[$i] as $d | ($A|map(select($d > .d and .b > 0.2999))|group_by(.se)|map({key: .[0].se, value: {n: length, p90: (map(.w)|pct(0.9)), p95: (map(.w)|pct(0.95))}})|from_entries) as $Q | $A[] | select(.d == $d) | . + {di: $i, q: ($Q[.se] // null)}' R > S/g940.jsonl
```
Check: 39,824 rows on 49 dates; 39,807 with bid 30c+; 17 empty-book legs (58.8% hit against a 95c ask).

### G2a period panel: width by series group and absolute × relative cells (S/g940.jsonl)
Prefix with `cell`, then:
```
def ac: (if 5 > .w then "A4" elif 8 > .w then "A57" else "A8" end); def rc: (if (.q.p90 + 1) > .w then "R90" elif (.q.p95 + 1) > .w then "R95" else "ROUT" end); {n: length, dates: (map(.d)|unique|length), bb: (map(select(.b > 0.2999))|length), empty: (map(select(0.3 > .b))|if length == 0 then null else {n: length, hit: ((map(.y)|add / length) * 1000|round / 10), ask: ((map(.a)|add / length) * 1000|round / 10)} end), caps: (map(select(.q != null and .q.n > 99))|group_by([.sp, .mt])|map({k: [.[0].sp, .[0].mt], p90: (map(.q.p90)|unique), p95: (map(.q.p95)|unique)})), width: (map(select(.b > 0.2999))|group_by([.sp, .mt])|map({k: [.[0].sp, .[0].mt], n: length, w5p: (map(select(.w > 4))|length), w8p: (map(select(.w > 7))|length)})), cells: (map(select(.di > 2 and .q != null and .q.n > 99 and .b > 0.2999))|group_by([.sp, ac, rc])|map({k: (.[0]|[.sp, ac, rc]), mid: cell(.mid), ask: cell(.a)}))}
```
Check: NBA A4 R90 21,054 legs, +0.2 vs mid (z 0.36); NBA A8 ROUT 336 legs, −4.8 (z −1.90); NBA SPREAD 16,015 legs, 6,012 at 5c+.

### G2b period panel: rule contest and market-type tables at ask 90c+ (S/g940.jsonl)
Prefix with `cell`, then:
```
def tstat: length as $n | (add / $n) as $m | (map(. - $m)|map(. * .)|add / ($n - 1)|sqrt) as $s | {nd: $n, md_pp: ($m * 10000|round / 100), t: (if $s > 0 then ($m / ($s / ($n|sqrt)) * 100|round / 100) else null end)}; def ac: (if 5 > .w then "A4" elif 8 > .w then "A57" else "A8" end); def keep($r): (if $r == "U4" then 5 > .w elif $r == "U5" then 6 > .w elif $r == "S90" then (.q.p90 + 1) > .w elif $r == "S95" then (.q.p95 + 1) > .w else true end); map(select(.di > 2 and .q != null and .q.n > 99 and .b > 0.2999 and .a > 0.895)) as $R | {contest: (["NBA","NHL"]|map(. as $g | ($R|map(select(.sp == $g))) as $G | {g: $g, rules: (["ALL","U4","U5","S90","S95"]|map(. as $r | ($G|map(select(keep($r)))) as $K | {r: $r, mid: ($K|cell(.mid)), ask: ($K|cell(.a)), paired_vs_U4: ($G|group_by(.di)|map(. as $D | ($D|map(select(keep($r)))) as $ka | ($D|map(select(keep("U4")))) as $kb | select(($ka|length) > 0 and ($kb|length) > 0) | (($ka|map(.y - .a)|add / length) - ($kb|map(.y - .a)|add / length)))|tstat)}))})), by_mt_w: ($R|group_by([.mt, .sd, ac])|map({k: (.[0]|[.mt, .sd, ac]), mid: cell(.mid), ask: cell(.a)}))}
```
Check: NBA U4 10,859 legs hit 92.1; S90 17,796 legs, paired −0.57 pp (t −1.50, 45 dates); TOTAL no A4 2,244 legs, +0.7 vs mid; TEAMTOTAL yes A4 225 legs, +4.5 (z 3.09).

### U1 NBA sides to distinct players (J)
```
jq -s -c 'def r2: (. * 100|round / 100); def ab: if 0 > . then 0 - . else . end; map(select(.sp == "nba")) | group_by(.d) | map({d: .[0].d, gm: (map(.g)|unique|length), sides90: (map(select(.qc == "TIGHT" and .a > 0.895))|length), units90: (map(select(.qc == "TIGHT" and .a > 0.895)|.ent)|unique|length), yes_units90: (map(select(.qc == "TIGHT" and .a > 0.895 and .sd == "yes")|.ent)|unique|length), yes_sides90: (map(select(.qc == "TIGHT" and .a > 0.895 and .sd == "yes"))|length), units95: (map(select(.qc == "TIGHT" and .a > 0.945)|.ent)|unique|length)}) | sort_by(.d) as $S | ($S|length) as $n | {dates: $n, games: ($S|map(.gm)|add), sides90_pg: ((($S|map(.sides90)|add) / ($S|map(.gm)|add))|r2), units90_pg: ((($S|map(.units90)|add) / ($S|map(.gm)|add))|r2), yes_sides90_pg: ((($S|map(.yes_sides90)|add) / ($S|map(.gm)|add))|r2), yes_units90_pg: ((($S|map(.yes_units90)|add) / ($S|map(.gm)|add))|r2), units95_pg: ((($S|map(.units95)|add) / ($S|map(.gm)|add))|r2), unit_share: ((($S|map(.units90)|add) / ($S|map(.sides90)|add))|r2), wape_units90: (([range(3; $n) as $i | ($S[0:$i]) as $E | $S[$i] as $t | [$t.units90, (($t.units90 - ((($E|map(.units90)|add) / ($E|map(.gm)|add)) * $t.gm))|ab)]]) as $X | ((($X|map(.[1])|add) / ($X|map(.[0])|add))|r2)), dec26: $S[$n - 1]}' J
```
Check: 36.44 sides and 12.5 players per game; unit share 0.34; error share 0.06; Dec 26: 295 sides, 96 players.

### Calculator
```
jq -n -c '{p16_927: (pow(0.927; 16)), ten_tight: (pow(0.927; 10)), nine_tight_one_empty: (pow(0.927; 9) * 0.385), p10_eff_tight: (pow(0.927 / 0.932; 10)), p10_eff_wide57: (pow(0.873 / 0.898; 10)), p10_eff_wide8: (pow(0.816 / 0.894; 10))}'
```
Values: 0.2974, 0.4686, 0.1946, 0.9476, 0.7540, 0.4014.

## jq notes from this run

- Comparisons are written as `a > b` only, and multiplications never put `*` directly before `(`. Both forms have been refused in this runner.
- The transient-wide lead in B1 looked real in aggregate and failed on date concentration; print `et_dates` before reading any small cell.
