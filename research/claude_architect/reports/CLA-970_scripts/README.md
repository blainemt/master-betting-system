# CLA-970 scripts

Every number in the CLA-970 report came from the single-line `jq` programs below, pasted inline (Python and DuckDB are refused in the parallel runner; `jq -f` is refused too). No database and no parquet was read. `R` = `research/claude_architect/reports`, `S` = `R/CLA-970_scripts`. Run from the repo root with absolute paths.

## Inputs (all written by sibling briefs; none holds a result dated Dec 27 or later)

| File | Rows | What |
|---|---|---|
| `R/CLA-961_scripts/m961_mlb.jsonl` | 25,995 | MLB strikeout rungs, tight two-sided quotes: `d, g` (gamePk_pitcherId), `rung, m, b, a, y` |
| `R/CLA-961_scripts/m961_per.jsonl` | 66,975 | Kalshi period markets: `d, g, sp, mt, per, m, b, a, y` |
| `R/CLA-952_scripts/u_all.jsonl` | 64,282 | Unified 80c+ legs: `src, d, g, cls, cat, m, a, w, y` (placed rows are scored at the ask) |
| `R/CLA-781_scripts/g781.jsonl` | 32,100 | Tracker legs: first quote `a0, b0`, last quote `a1, b1`, mid `m`, width `w`, `cp1` (cal_p), `mp1` (raw model), `y` |
| `R/CLA-949_scripts/a0_nfl.jsonl` | NFL games 1999–2026 | `se, gt, sl` (closing spread, positive = home favoured), `res` (home margin) |
| `R/CLA-558_scripts/oc_{nba,ncaab,ncaaf,mlb}.jsonl` | 344 / 2,233 / 311 / 10,453 | Open/close game tables. NBA `sc` (book convention, negative = home favoured), `hm`; NCAAB `pf_c, yf`; NCAAF and MLB `ph_c, yh` |
| `R/CLA-294_scripts/d_market_baseline.jsonl` | 34 | Stored closing-favourite win rates by threshold (MLB, NCAAB, NCAAF, NHL) |

## Stage file

`s1_mlb_starts.jsonl` (4,075 rows, one per pitcher start): `g, d, pid, nr` (quoted rungs), `s` (start surprise = sum of y − m over rungs), `legs[]`, `np` (prior starts), `lall`, `l3`, `l1` (mean surprise over all prior, last 3, last 1 start; null when not available).

```
jq -s -c 'group_by(.g) | map({g: .[0].g, d: .[0].d, pid: (.[0].g | split("_")[1]), nr: length, s: (map(.y - .m) | add), legs: map({rung, m, b, a, y})}) | group_by(.pid) | map(sort_by(.d) | . as $S | [range(0; length) as $i | $S[$i] as $c | $S[:$i] as $P | ($P | map(select(.d < $c.d))) as $Q | $c + {np: ($Q | length), lall: (if ($Q | length) > 0 then (($Q | map(.s) | add) / ($Q | length)) else null end), l3: (if ($Q | length) >= 3 then (($Q[-3:] | map(.s) | add) / 3) else null end), l1: (if ($Q | length) >= 1 then $Q[-1].s else null end)}]) | .[] | .[]' R/CLA-961_scripts/m961_mlb.jsonl > S/s1_mlb_starts.jsonl
```

## Programs

### A1. NFL walk-forward cut by season (report 4.1)

```
jq -s -c 'map(select(.gt == "REG" and .sl != null and .res != null and .sl != 0)) | map({se, a: (if .sl < 0 then (0 - .sl) else .sl end), w: (if (.sl > 0 and .res > 0) or (.sl < 0 and .res < 0) then 1 elif .res == 0 then 0.5 else 0 end)}) as $R | [range(2005; 2027)] | map(. as $S | ($R | map(select(.se < $S))) as $TR | ([3, 3.5, 4, 4.5, 5, 5.5, 6, 6.5, 7, 7.5, 8, 9, 10] | map(. as $c | ($TR | map(select(.a >= $c))) as $X | select((($X | map(.w) | add) / ($X | length)) >= 0.75) | $c) | .[0]) as $thr | ($R | map(select(.se == $S))) as $TE | ($TE | map(select(.a >= $thr))) as $P | {se: $S, thr: $thr, games: ($TE | length), picks: ($P | length), wins: ($P | map(.w) | add)}) | {rows: (map([.se, .thr, .games, .picks, .wins])), tot: {games: (map(.games) | add), picks: (map(.picks) | add), wins: (map(.wins) | add)}, sq: (map(.wins - 0.75 * .picks) | {s: add, ss: (map(. * .) | add)})}' R/CLA-949_scripts/a0_nfl.jsonl
```

Golden: games 5,676, picks 2,517, wins 1,951; `sq.s` 63.25, `sq.ss` 601.6875 (t = 63.25 / sqrt(601.6875) = 2.58); 2026 row `[2026, 4.5, 230, 114, 87]`.

### A2. Expanding-date cut for the other sports (report 4.1)

Shared definitions (paste in front of each sport's mapping):

```
def wf($G): group_by(.d) | reduce .[] as $day ({n: ($G | map(0)), w: ($G | map(0)), out: []}; . as $st | ([range(0; $G | length) | select($st.n[.] >= 100 and ($st.w[.] / $st.n[.]) >= 0.75)] | .[0]) as $i | .out += [{d: $day[0].d, thr: (if $i == null then null else $G[$i] end), games: ($day | length), picks: (if $i == null then 0 else ($day | map(select(.s >= $G[$i])) | length) end), wins: (if $i == null then 0 else (($day | map(select(.s >= $G[$i]) | .w) | add) // 0) end)}] | .n = [range(0; $G | length) as $j | $st.n[$j] + ($day | map(select(.s >= $G[$j])) | length)] | .w = [range(0; $G | length) as $j | $st.w[$j] + (($day | map(select(.s >= $G[$j]) | .w) | add) // 0)]) | .out; def summ: map(select(.thr != null)) | {dates: length, games: (map(.games) | add), picks: (map(.picks) | add), wins: (map(.wins) | add), thr_first: .[0].thr, thr_last: .[-1].thr, t75: ((map(.wins - 0.75 * .picks) | add) / (map((.wins - 0.75 * .picks) | . * .) | add | sqrt))} | . + {acc: (.wins / .picks), cover: (.picks / .games)};
```

Row mappings and grids:

- NBA (`oc_nba.jsonl`): `map(select(.sc != null and .sc != 0 and .hm != null) | {d, s: (if .sc < 0 then (0 - .sc) else .sc end), w: (if (.sc < 0 and .hm > 0) or (.sc > 0 and .hm < 0) then 1 else 0 end)})`, grid `[range(0; 25) | . * 0.5]`.
- NCAAB (`oc_ncaab.jsonl`): `map(select(.pf_c != null and .yf != null) | {d, s: .pf_c, w: .yf})`, grid `[range(0; 41) | 0.5 + . * 0.01]`.
- NCAAF, MLB (`oc_ncaaf.jsonl`, `oc_mlb.jsonl`): `map(select(.ph_c != null and .yh != null) | {d, s: (if .ph_c >= 0.5 then .ph_c else (1 - .ph_c) end), w: (if .ph_c >= 0.5 then .yh else (1 - .yh) end)})`, same probability grid.

Golden: NBA 344 games, favourite 0.6831, walk-forward 134 picks / 98 wins, cut 3 → 5. NCAAB 2,065 games, 1,854 picks / 1,379 wins. NCAAF 84 picks / 68 wins. MLB 5 picks / 1 win, share at 0.75+ 0.0041.

### A3. Kalshi favourites (report 4.2)

Period winners: `map(select(.mt == "WIN")) | group_by(.g + "/" + .per) | map(max_by(.m) ...)` on `m961_per.jsonl`, width under 6c. Golden: NBA 1,829 favourites, hit 0.5249, 19 at 0.75+ (hit 0.842); NHL 1,050, hit 0.4105.

NCAAB moneyline: `map(select(.s == "ncaab" and .cls == "ml" and .m != null and .y != null and .w != null and .w < 6)) | group_by(.g) | map(max_by(.m))` on `g781.jsonl`. Golden: 428 games; 270 at 0.75+, hit 0.9148; 0.96+ band 92 of 92.

### A4. Murphy decomposition, 2c bins (report 4.3)

```
jq -s -c 'map(select(.m >= 0.9 and .y != null)) | group_by(.src + "/" + .cat) | map(. as $R | (length) as $N | ((map(.y) | add) / $N) as $yb | ($R | group_by(((.m * 100 + 0.0001) / 2 | floor)) | map({n: length, mb: ((map(.m) | add) / length), yb: ((map(.y) | add) / length)})) as $B | {k: (.[0].src + "/" + .[0].cat), n: $N, hit: $yb, mid: ((map(.m) | add) / $N), brier: ((map((.y - .m) | . * .) | add) / $N), unc: ($yb * (1 - $yb)), rel: (($B | map(.n * ((.mb - .yb) | . * .)) | add) / $N), res: (($B | map(.n * ((.yb - $yb) | . * .)) | add) / $N), bins: ($B | map([.n, (.mb * 1000 | round / 10), (.yb * 1000 | round / 10)]))})' R/CLA-952_scripts/u_all.jsonl
```

Golden: `plc/PFLOOR` n 346, bins `[90,90.5,88.9],[102,92.4,81.4],[71,94.3,88.7],[37,96.4,100],[46,98.4,100]`; `trk/CEIL` n 3,247, rel 0.000152, res 0.000163.

### A5. AUC inside the 90c+ set (report 4.4)

```
jq -s -c 'def auc(f): (map(.y) | add) as $H | (length - $H) as $M | if $H == 0 or $M == 0 then null else (group_by(f) | reduce .[] as $G ({c: 0, rs: 0}; .rs += (($G | map(.y) | add) * (.c + (($G | length) + 1) / 2)) | .c += ($G | length)) | (.rs - $H * ($H + 1) / 2) / ($H * $M)) end; map(select(.m != null and .m >= 0.9 and .w != null and .w < 6 and .y != null and .cp1 != null and .mp1 != null)) | group_by(.s + "/" + .cls) | map(. as $R | {k: (.[0].s + "/" + .[0].cls), n: length, miss: (length - (map(.y) | add)), auc_mid: auc(.m), auc_ask: auc(.a1), auc_cal: auc(.cp1), auc_raw: auc(.mp1), bydate: ($R | group_by(.d) | map(select((length - (map(.y) | add)) >= 3 and (map(.y) | add) >= 3) | {dm: (auc(.m) - auc(.cp1)), dr: (auc(.m) - auc(.mp1))}) | {dates: length, mid_gt_cal: (map(select(.dm > 0)) | length), mean_dm: (if length > 0 then ((map(.dm) | add) / length) else null end), se_dm: (if length > 1 then ((((map(.dm * .dm) | add) / length) - (((map(.dm) | add) / length) | . * .)) / (length - 1) | sqrt) else null end)})})' R/CLA-781_scripts/g781.jsonl
```

Golden: `nba/no_ceiling` n 2,711, misses 167, AUC mid 0.5652, cal 0.5637, raw 0.5414.

### B1. MLB start-level carry (report 5.1)

```
jq -s -c 'def ols(f): map(select(f != null)) | {n: length, sxx: (map(f * f) | add), sxy: (map(f * .s) | add)} as $A | (group_by(.d) | map({u: (map(f * (.s - ($A.sxy / $A.sxx) * f)) | add)}) | map(.u * .u) | add) as $M | {n: $A.n, b: ($A.sxy / $A.sxx), se: (($M | sqrt) / $A.sxx)}; {l1: ols(.l1), l3: ols(.l3), lall: ols(.lall), hot: (map(select(.l3 != null and .l3 >= 1)) | length), cold: (map(select(.l3 != null and .l3 <= -1)) | length)}' S/s1_mlb_starts.jsonl
```

Golden: l1 b 0.0031 (se 0.0182, n 3,823); l3 b 0.0181 (se 0.0294, n 3,356); lall b −0.0523 (se 0.0461); hot 649, cold 546.

### B2. MLB 90c+ legs by luck class (report 5.1)

```
jq -s -c 'map(.legs as $L | . as $S | $L[] | select(.b > 0.001 and .a < 0.999) | (if .m >= 0.5 then {sd: "floor", mf: .m, af: .a, yf: .y, x: 1} else {sd: "ceil", mf: (1 - .m), af: (1 - .b), yf: (1 - .y), x: -1} end) as $F | select($F.mf >= 0.9) | $F + {d: $S.d, g: $S.g, l3: $S.l3}) | map(. + {cl: (if .l3 == null then "NA" elif .l3 >= 1 then "HOT" elif .l3 <= -1 then "COLD" else "MID" end)}) | group_by(.sd + "/" + .cl) | map((group_by(.d) | map((map(.yf - .mf) | add))) as $D | {k: (.[0].sd + "/" + .[0].cl), n: length, st: (map(.g) | unique | length), hit: ((map(.yf) | add) / length), mid: ((map(.mf) | add) / length), ask: ((map(.af) | add) / length), gap: (($D | add) / length), z: (($D | add) / ($D | map(. * .) | add | sqrt))})' S/s1_mlb_starts.jsonl
```

Golden: `ceil/MID` n 2,451, gap −0.01726, z −2.79; `floor/NA` n 156, gap +0.0407, z 2.42.

### B3. Walk-forward carry offset (report 5.1 and 5.2)

MLB:

```
jq -s -c 'def clip: if . < 0.005 then 0.005 elif . > 0.995 then 0.995 else . end; map(.legs as $L | . as $S | $L[] | select(.b > 0.001 and .a < 0.999) | (if .m >= 0.5 then {sd: "floor", mf: .m, yf: .y, x: 1} else {sd: "ceil", mf: (1 - .m), yf: (1 - .y), x: -1} end) as $F | select($F.mf >= 0.8 and $S.l3 != null) | $F + {d: $S.d, z: ($F.x * $S.l3)}) | group_by(.d) as $D | reduce $D[] as $day ({sxx: 0, sxy: 0, out: []}; (if .sxx > 0 then (.sxy / .sxx) else 0 end) as $b | .out += ($day | map(. + {b: $b, q: ((.mf + $b * .z) | clip)})) | .sxx += ($day | map(.z * .z) | add) | .sxy += ($day | map(.z * (.yf - .mf)) | add)) | .out as $O | {bfinal: (.sxy / .sxx), cells: ([["all80", 0.8, "x"], ["floor90", 0.9, "floor"], ["ceil90", 0.9, "ceil"], ["all90", 0.9, "x"]] | map(. as $C | ($O | map(select(.mf >= $C[1] and ($C[2] == "x" or .sd == $C[2])))) as $X | ($X | group_by(.d) | map(map(((.yf - .q) * (.yf - .q)) - ((.yf - .mf) * (.yf - .mf))) | add)) as $DD | {cell: $C[0], n: ($X | length), dates: ($DD | length), dbrier: (($DD | add) / ($X | length)), t: (($DD | add) / ($DD | map(. * .) | add | sqrt))}))}' S/s1_mlb_starts.jsonl
```

Golden: all80 n 10,897, dbrier +0.000122, t 1.53.

NBA and NHL tracker legs use the same reduce after this feature step on `g781.jsonl`:

```
map(select(.s == "nba" or .s == "nhl") | select(.m != null and .w != null and .w < 6 and .y != null) | {d, g, s, cls, m, y, pl: (.l | split("-")[2]), x: (if .side == "yes" then 1 else -1 end)}) | group_by(.pl) | map(. as $P | $P[] | . as $c | ($P | map(select(.d < $c.d))) as $Q | $c + {H: (if ($Q | length) >= 5 then (($Q | map(.x * (.y - .m)) | add) / ($Q | length)) else null end)}) | map(select(.H != null) | . + {z: (.x * .H)})
```

Golden: 12,619 legs, 477 players, final slope 0.0305; m90 n 3,142, dbrier +0.000265, t 1.85; class cells `nba/no_ceiling/AGAINST` n 733, gap +0.0184, z 1.88 (classes cut at z ±0.05).

### C1. Null strategies and promotion rules (report 6)

```
jq -s -c 'def hsh: explode | reduce .[] as $c (7; (. * 31 + $c) % 1000003); def tcl(f): (group_by(.d) | map(map(f) | add)) as $D | (($D | add) / ($D | map(. * .) | add | sqrt)); map(select(.a0 != null and .b0 != null and .a0 >= 0.9 and .a0 < 1 and (.a0 - .b0) < 0.0501 and .m != null and .y != null)) | map({l, d, g, tip, k: ((.l | hsh) % 10), e: (.y - .a0), e0: (.y - (.a0 + .b0) / 2), c: (.m - .a0)}) as $R | (($R | map(.e) | add) / ($R | length)) as $me | (($R | map(.c) | add) / ($R | length)) as $mc | {deff: {e_game: (($R | group_by(.g) | map(map(.e - $me) | add) | map(. * .) | add) / ($R | map((.e - $me) | . * .) | add)), e_date: (($R | group_by(.d) | map(map(.e - $me) | add) | map(. * .) | add) / ($R | map((.e - $me) | . * .) | add)), c_game: (($R | group_by(.g) | map(map(.c - $mc) | add) | map(. * .) | add) / ($R | map((.c - $mc) | . * .) | add)), c_date: (($R | group_by(.d) | map(map(.c - $mc) | add) | map(. * .) | add) / ($R | map((.c - $mc) | . * .) | add))}, win: ($R | group_by(.k) | map(sort_by([.d, .tip, .l]) | . as $S | [range(0; 3) as $i | $S[($i * 300):(($i + 1) * 300)] | select(length == 300) | {gm: (if (map(.e) | add) > 0 then 1 else 0 end), fair: (if (map(.e0) | add) > 0 then 1 else 0 end), clvpos: (if (map(.c) | add) > 0 then 1 else 0 end), te: tcl(.e), te0: tcl(.e0), tc: tcl(.c)}]) | add | {windows: length, gm: (map(.gm) | add), fair: (map(.fair) | add), clvpos: (map(.clvpos) | add), te3: (map(select(.te >= 3)) | length), te0_2: (map(select(.te0 >= 2)) | length), te0_3: (map(select(.te0 >= 3)) | length), tc_max: (map(.tc) | max)})}' R/CLA-781_scripts/g781.jsonl
```

Golden: 9,310 legs, 868 games, 21 dates; design effects e_game 1.494, e_date 0.907, c_game 3.292, c_date 35.81; 29 windows, gm 4, fair 18, clvpos 0, te3 0, te0_2 1, tc_max −1.84. Per-leg SD of `e` 0.2509, of `c` 0.01049.

Mid-basis closing-line value replaces `c` with `c0: (.m - (.a0 + .b0) / 2)` and adds the unclustered `def tnaive(f): (map(f) | add) / (map(f | . * .) | add | sqrt);`. Golden: positive in 17 of 29 windows; unclustered |t| at or above 2 in 7; date-clustered in 1; none at 3; 7.3 dates per window.

## Traps met in this run

- A design effect computed on uncentred sums is dominated by the mean (385 instead of 35.8 for closing-line value by date). Centre first.
- `group_by(.g)` on the period panel needs the period in the key (`.g + "/" + .per`); a period winner market has two or three outcomes including a tie.
- The MLB `floor/NA` cell (fewer than 3 prior starts) is two-thirds 2+ strikeout floors, which is the S931-1 lead of CLA-931 and not a new-pitcher effect.
- A `grep -o` with a long bracketed alternation was refused as "multiple operations"; plain `grep -i -E` with `cut -c` worked for reading saved pages.
- `ls … | grep …` chains and `cmd; cmd` chains were refused; run each as its own call.
