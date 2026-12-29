# CLA-622 scripts — NHL-10 empty-net share: live state, sharp steam, goalie news

Research only. Built 2026-12-28, 05:30–06:00 PT, by Claude Architect worker 3. Everything ran as inline jq: `python3 -c` was refused ("requires approval"), so `cla622_en_live_gate.py` was **never executed**. No SQLite, parquet or network was used. No game dated 2026-12-27 or later is read: every extract filters on Pacific date `< 2026-12-27`.

Path shorthand below: `R` = `/workspace/master-betting/research/claude_architect/reports`, `O` = `R/CLA-622_scripts`, `G` = `/workspace/master-betting/data/raw/grading`. Type them out in full when running, because the runner refuses shell variables.

## Files

| File | Rows | Content |
|---|---:|---|
| `gl622.jsonl` | 317 | ESPN games Oct 28–Dec 26: `pho`/`phc` no-vig home win probability at DraftKings open and close, `ou`, `ouo` (open total line), `pov_o`/`pov_c` (no-vig over probability at open and close), finals `hs`/`as_` |
| `st622.jsonl` | 17,108 | Live state panel, 611 games × checkpoints (0–2100 every 300 s, 2400–3540 every 60 s): `h`/`a` score at T, `H`/`A` final, remaining regulation goals `rh`/`ra`, of which empty-net `reh`/`rea` and six-on-five `rxh`/`rxa` (null for ESPN games) |
| `wf622.jsonl` | 5,083 | Walk-forward test rows (folds Nov 16, Dec 1, Dec 13 → Dec 27): `Y`, `M0`, `M2` arrays for [ext, keep, add1, add2] |
| `kq622.jsonl` | 4,896 | CLA-075 in-game Kalshi NHL quotes (P1–P3, Dec 9–13) with state, M2 probability `p` of YES (trained before Dec 9), result `y` |
| `g622.jsonl` | 317 | Favourite-side game panel: `pfc`/`pfo` (close/open), `fm` final margin, `fen`/`den` empty-net goals, `fpull`/`dpull`, `tot`, `ou`, `poc`/`poo`, `chk` (box = ESPN score, 317 of 317) |
| `res_L1_state_table.json` | | Report §3.1 |
| `res_L2_walkforward.json` | | Report §3.2 (lead ≥ 1 only) |
| `res_L3_kalshi_live.json` | | Report §3.3 |
| `res_L4_kalshi_no_distance.json` | | Report §3.4 |
| `res_T1_stale_hazard.json`, `res_T2_pull_timing.json` | | Report §3.5 |
| `res_S1_steam.json`, `res_S3_mlsteam_totals.json` | | Report §4.1 |
| `res_S2_placed_gameline_steam.json` | | Report §4.2 |
| `res_N1_goalie_news.json` | | Report §4.3 |
| `res_P1_star_floor_rescue.json` | | Report §6 (star floors) |
| `cla622_en_live_gate.py` | | Unexecuted prototype: cell builder, gate, shadow writer, `--selftest` |

## Golden values

| Check | Value |
|---|---|
| Games in state panel / with an empty-net goal | 611 / 200 |
| Non-empty-net regulation goals per team per 60 (all games) | 2.8797 |
| Walk-forward rows (lead ≥ 1) / games | 4,061 / 262 |
| Kalshi first-observation 85–99c sides / games / tickers | 1,367 / 28 / 406 |
| Steam panel / median and p90 abs move | 317 / 0.0208 / 0.0483 |
| Goalie-context games | 234 |

## Programs (as run, one line each)

### gl622.jsonl
```
cat G/espn_nhl_*.json | jq -c 'def ip(o): (o | tostring | tonumber? // null) as $x | if $x == null then null elif $x < 0 then (0 - $x) / ((0 - $x) + 100) else 100 / ($x + 100) end; def nv(a; b): if a == null or b == null then null else (a / (a + b) * 10000 | round / 10000) end; .header.competitions[0] as $c | ((($c.date[0:16] + ":00Z") | fromdateiso8601) - 28800 | strftime("%Y-%m-%d")) as $d | select($d < "2026-12-27") | (.pickcenter // [] | first) as $pk | ($pk.moneyline // {}) as $ml | ($pk.total // {}) as $tt | {gid: .header.id, d: $d, st: $c.date, h: ([$c.competitors[] | select(.homeAway == "home") | .team.abbreviation] | first), a: ([$c.competitors[] | select(.homeAway == "away") | .team.abbreviation] | first), hs: ([$c.competitors[] | select(.homeAway == "home") | .score | tonumber] | first), as_: ([$c.competitors[] | select(.homeAway == "away") | .score | tonumber] | first), pho: nv(ip($ml.home.open.odds); ip($ml.away.open.odds)), phc: nv(ip($ml.home.close.odds); ip($ml.away.close.odds)), ou: $pk.overUnder, ouo: (($tt.over.open.line // "") | ltrimstr("o") | tonumber? // null), pov_o: nv(ip($tt.over.open.odds); ip($tt.under.open.odds)), pov_c: nv(ip($tt.over.close.odds); ip($tt.under.close.odds)), lpe: ([.plays[] | select(.type.text == "Period End") | .period.number] | max)}' > O/gl622.jsonl
```

### st622.jsonl
```
cat R/CLA-075_scripts/nhl_goals.jsonl R/CLA-248_scripts/stage1c_espn_goals.jsonl | jq -n -c '[inputs] | (map(select(has("goals")) | .d) | max) as $dmax | map(if has("goals") then {g: (.id | tostring), src: "nhl", d, H: .hs, A: .as, G: [.goals[] | {t, s, en, x6}]} elif .d > $dmax then {g: .espn, src: "espn", d, H: .hsc, A: .asc, G: [.E[] | select(.per <= 4) | {t: ((.per - 1) * 1200 + .sec), s: .sd, en, x6: null}]} else empty end) | map(select(.d < "2026-12-27")) | .[] | . as $g | ([range(0; 2400; 300)] + [range(2400; 3600; 60)])[] as $T | ([$g.G[] | select(.t <= $T)]) as $P | ([$g.G[] | select(.t > $T and .t <= 3600)]) as $Q | {g: $g.g, src: $g.src, d: $g.d, T: $T, h: ([$P[] | select(.s == "h")] | length), a: ([$P[] | select(.s == "a")] | length), H: $g.H, A: $g.A, reh: ([$Q[] | select(.s == "h" and .en)] | length), rea: ([$Q[] | select(.s == "a" and .en)] | length), rxh: ([$Q[] | select(.s == "h" and .x6 == true)] | length), rxa: ([$Q[] | select(.s == "a" and .x6 == true)] | length), rh: ([$Q[] | select(.s == "h")] | length), ra: ([$Q[] | select(.s == "a")] | length)}' > O/st622.jsonl
```

### res_L1_state_table.json (on O/st622.jsonl)
```
jq -s -c 'def pm($k; $mu): (if $k == 0 then 1 else reduce range(1; $k + 1) as $i (1; . * $mu / $i) end) * ($mu * -1 | exp); def m0($L; $R; $lam; $k): ($lam * $R) as $mu | [range(0; 9) as $x | range(0; 9) as $y | (pm($x; $mu) * pm($y; $mu)) as $w | ($L + $x - $y) as $m | if $m == 0 then ($w * 0.5 | [1, .], [-1, .]) else [$m, $w] end] | map(select(.[0] >= $k) | .[1]) | add; (map(select(.T == 0)) | ((map(.rh + .ra - .reh - .rea) | add) / (length * 2 * 3600))) as $lam | map(. as $r | (if .h >= .a then {L: (.h - .a), fm: (.H - .A), le: .reh, te: .rea, lx: .rxh, tx: .rxa, tr: .ra} else {L: (.a - .h), fm: (.A - .H), le: .rea, te: .reh, lx: .rxa, tx: .rxh, tr: .rh} end) as $s | {T, L: ([$s.L, 3] | min), fm: (if $s.L == 0 then ((.H - .A) | fabs) else $s.fm end), cf: ((if $s.L == 0 then ((.H - .A) | fabs) else $s.fm end) - $s.le + $s.te), le: $s.le, lx: $s.lx, tr: $s.tr, add: (.H + .A - .h - .a), adde: (.H + .A - .h - .a - .reh - .rea)}) | map(select(.T == 2400 or .T == 3000 or .T == 3300 or .T == 3420 or .T == 3480 or .T == 3540)) | group_by([.T, .L]) | map(. as $c | length as $n | ($c[0].T) as $T | ($c[0].L) as $L | {T: $T, L: $L, n: $n, en: ((map(select(.le > 0)) | length) / $n * 1000 | round / 10), x6tr: ((map(select(.tr > 0)) | length) / $n * 1000 | round / 10), ext: ((map(select(.fm >= $L + 1)) | length) / $n * 1000 | round / 10), ext_cf: ((map(select(.cf >= $L + 1)) | length) / $n * 1000 | round / 10), ext_m0: (m0($L; 3600 - $T; $lam; $L + 1) * 1000 | round / 10), keep: ((map(select(.fm >= ([$L, 1] | max))) | length) / $n * 1000 | round / 10), keep_m0: (m0($L; 3600 - $T; $lam; ([$L, 1] | max)) * 1000 | round / 10), add1: ((map(select(.add >= 1)) | length) / $n * 1000 | round / 10), add1e: ((map(select(.adde >= 1)) | length) / $n * 1000 | round / 10), add2: ((map(select(.add >= 2)) | length) / $n * 1000 | round / 10)}) | {lam_per_team_60: ($lam * 3600), cells: .}' O/st622.jsonl > O/res_L1_state_table.json
```
Note: the field `x6tr` is "trailing team scores any regulation goal after T" (not six-on-five specifically). L is clipped at 3, so the L = 3 row pools leads of 3+.

### wf622.jsonl (walk-forward rows)
```
jq -s -c 'def pm($k; $mu): (if $k == 0 then 1 else reduce range(1; $k + 1) as $i (1; . * $mu / $i) end) * ($mu * -1 | exp); def m0($L; $R; $lam; $k): ($lam * $R) as $mu | [range(0; 9) as $x | range(0; 9) as $y | (pm($x; $mu) * pm($y; $mu)) as $w | ($L + $x - $y) as $m | if $m == 0 then ($w * 0.5 | [1, .], [-1, .]) else [$m, $w] end] | map(select(.[0] >= $k) | .[1]) | add; def pa($R; $lam; $k): (2 * $lam * $R) as $mu | 1 - ([range(0; $k) | pm(.; $mu)] | add); map(select(.T >= 2400) | (if .h >= .a then {L: (.h - .a), fm: (.H - .A)} else {L: (.a - .h), fm: (.A - .H)} end) as $s | select($s.L <= 3) | {g, d, T, L: $s.L, fm: (if $s.L == 0 then ((.H - .A) | fabs) else $s.fm end), add: (.H + .A - .h - .a), ne: (.rh + .ra - .reh - .rea)}) as $P | [["2026-11-16", "2026-12-01"], ["2026-12-01", "2026-12-13"], ["2026-12-13", "2026-12-27"]] | map(. as $f | ($P | map(select(.d < $f[0]))) as $TR | ($P | map(select(.d >= $f[0] and .d < $f[1]))) as $TE | (($TR | map(select(.T == 2400)) | map(.ne) | add) / (($TR | map(select(.T == 2400)) | length) * 2 * 1200)) as $lam | ($TR | group_by([.T, .L]) | map({key: "\(.[0].T)_\(.[0].L)", value: {n: length, ext: (map(select(.fm >= .L + 1)) | length), keep: (map(select(.fm >= ([.L, 1] | max))) | length), a1: (map(select(.add >= 1)) | length), a2: (map(select(.add >= 2)) | length)}}) | from_entries) as $C | $TE | map(. as $r | ($C["\($r.T)_\($r.L)"] // {n: 0, ext: 0, keep: 0, a1: 0, a2: 0}) as $c | (3600 - $r.T) as $R | {g: $r.g, f: $f[0], T: $r.T, L: $r.L, Y: [($r.fm >= $r.L + 1), ($r.fm >= ([$r.L, 1] | max)), ($r.add >= 1), ($r.add >= 2)] | map(if . then 1 else 0 end), M0: [m0($r.L; $R; $lam; $r.L + 1), m0($r.L; $R; $lam; ([$r.L, 1] | max)), pa($R; $lam; 1), pa($R; $lam; 2)]} | . + {M2: [(($c.ext + 20 * .M0[0]) / ($c.n + 20)), (($c.keep + 20 * .M0[1]) / ($c.n + 20)), (($c.a1 + 20 * .M0[2]) / ($c.n + 20)), (($c.a2 + 20 * .M0[3]) / ($c.n + 20))]})) | flatten | .[]' O/st622.jsonl > O/wf622.jsonl
```
The training rate `$lam` is the non-empty-net goal count in the last 20 minutes of regulation (rows at T = 2400) per team-second.

### res_L2_walkforward.json
```
jq -s -c 'def cs(f): length as $n | if $n < 2 then null else ((map(f) | add) / $n) as $m | (group_by(.g) | map((map(f) | add) - length * $m)) as $dd | ($dd | length) as $C | {m: ($m * 100000 | round / 100000), se: (((($dd | map(. * .) | add) * $C / ($C - 1)) | sqrt) / $n * 100000 | round / 100000), n: $n, games: $C} end; def band($A; $j; $mk; $lo): ($A | map(. as $r | ($r[$mk][$j]) as $p | (if $p >= 0.5 then {p: $p, y: $r.Y[$j], g: $r.g, s: "yes"} else {p: (1 - $p), y: (1 - $r.Y[$j]), g: $r.g, s: "no"} end)) | map(select(.p >= $lo))) as $B | ($B | length) as $n | if $n == 0 then {n: 0} else {n: $n, games: ($B | map(.g) | unique | length), side_no: ($B | map(select(.s == "no")) | length), pred: (($B | map(.p) | add) / $n * 1000 | round / 10), hit: (($B | map(.y) | add) / $n * 1000 | round / 10)} end; map(select(.L >= 1)) | . as $A | ["ext", "keep", "add1", "add2"] | to_entries | map(.key as $j | .value as $nm | ($A | map(select(.T >= 3300 and .L <= 2))) as $LT | {t: $nm, dB_all: ($A | cs(pow(.M2[$j] - .Y[$j]; 2) - pow(.M0[$j] - .Y[$j]; 2))), dB_late12: ($LT | cs(pow(.M2[$j] - .Y[$j]; 2) - pow(.M0[$j] - .Y[$j]; 2))), brier_all: {m0: ($A | map(pow(.M0[$j] - .Y[$j]; 2)) | add / length * 10000 | round / 10000), m2: ($A | map(pow(.M2[$j] - .Y[$j]; 2)) | add / length * 10000 | round / 10000)}, brier_late12: {m0: ($LT | map(pow(.M0[$j] - .Y[$j]; 2)) | add / length * 10000 | round / 10000), m2: ($LT | map(pow(.M2[$j] - .Y[$j]; 2)) | add / length * 10000 | round / 10000)}, b85_m0: band($A; $j; "M0"; 0.85), b85_m2: band($A; $j; "M2"; 0.85), b90_m0: band($A; $j; "M0"; 0.9), b90_m2: band($A; $j; "M2"; 0.9), b90_m0_late12: band($LT; $j; "M0"; 0.9), b90_m2_late12: band($LT; $j; "M2"; 0.9)}) | .[]' O/wf622.jsonl > O/res_L2_walkforward.json
```
A first version without `map(select(.L >= 1))` was discarded: tied states make ext/add1 trivially 1, and M0 is mis-specified there. It is counted in the ledger.

### kq622.jsonl
```
cat O/st622.jsonl R/CLA-075_scripts/kq_join.jsonl | jq -n -c 'reduce inputs as $r ({C: {}, Q: []}; if ($r | has("src")) then (if $r.d < "2026-12-09" then ($r | if .h >= .a then {L: (.h - .a), fm: (.H - .A)} else {L: (.a - .h), fm: (.A - .H)} end) as $s | ($r.H + $r.A - $r.h - $r.a) as $ad | if $s.L == 0 then .C["\($r.T)_0"] += [[($r.H - $r.A), $ad], [($r.A - $r.H), $ad]] elif $s.L <= 3 then .C["\($r.T)_\($s.L)"] += [[$s.fm, $ad]] else . end else . end) elif ($r.l == "nhl" and $r.per <= 3) then .Q += [$r] else . end) | .C as $C | .Q | map(. as $q | (3600 - $q.sr) as $T | (if $T < 2400 then (($T / 300) | floor) * 300 else ([((($T / 60) | floor) * 60), 3540] | min) end) as $Tg | (if $q.sel == "A" then ($q.as - $q.hs) else ($q.hs - $q.as) end) as $s | ($s | fabs) as $L | select($L <= 3) | ($C["\($Tg)_\($L)"] // []) as $cell | ($cell | length) as $n | select($n >= 10) | (if $q.m == "SPREAD" then (if $s >= 0 then ($cell | map(select(.[0] > $q.k)) | length) else ($cell | map(select((0 - .[0]) > $q.k)) | length) end) else ($cell | map(select(($q.hs + $q.as + .[1]) > $q.k)) | length) end) as $k | {e: $q.e, tk: $q.tk, m: $q.m, k: $q.k, T: $T, L: $L, s: $s, tot: ($q.hs + $q.as), n: $n, p: ($k / $n), ya: $q.ya, na: $q.na, yb: $q.yb, nb: $q.nb, age: $q.age, y: (if $q.yes then 1 else 0 end), t: $q.t}) | .[]' > O/kq622.jsonl
```
The M2 here is the raw empirical cell (no shrinkage, n ≥ 10), with T snapped down to the checkpoint grid (at most 59 s early in P3, 299 s in P1–P2).

### res_L3_kalshi_live.json
```
jq -s -c 'def cs(f): length as $n | if $n < 2 then null else ((map(f) | add) / $n) as $m | (group_by(.e) | map((map(f) | add) - length * $m)) as $dd | ($dd | length) as $C | [($m * 1000 | round / 10), (if $C > 1 then (((($dd | map(. * .) | add) * $C / ($C - 1)) | sqrt) / $n * 1000 | round / 10) else null end)] end; def summ: length as $n | if $n == 0 then {n: 0} else {n: $n, games: (map(.e) | unique | length), tickers: (map(.tk) | unique | length), ask: ((map(.a) | add) / $n * 1000 | round / 10), mid: ((map(.mid) | add) / $n * 1000 | round / 10), model: ((map(.p) | add) / $n * 1000 | round / 10), hit: ((map(.y) | add) / $n * 1000 | round / 10), r_ask: cs(.y - .a), r_model: cs(.y - .p), brier_mid: ((map(pow(.mid - .y; 2)) | add) / $n * 10000 | round / 10000), brier_model: ((map(pow(.p - .y; 2)) | add) / $n * 10000 | round / 10000)} end; [.[] | select(.ya != null and .na != null and .yb != null and .nb != null) | . as $r | ({sd: "yes", a: $r.ya, mid: (($r.ya + $r.yb) / 2), p: $r.p, y: $r.y}, {sd: "no", a: $r.na, mid: (($r.na + $r.nb) / 2), p: (1 - $r.p), y: (1 - $r.y)}) | . + {e: $r.e, tk: $r.tk, m: $r.m, T: $r.T, L: $r.L, s: $r.s, k: $r.k, tot: $r.tot, age: $r.age, t: $r.t} | select(.a >= 0.85 and .a <= 0.99)] | . as $A | ($A | group_by(.tk + .sd + ((.T / 300) | floor | tostring)) | map(first)) as $F | {all: ($A | summ), first_obs: ($F | summ), by_sens: ($F | group_by((.T >= 3000) and (.L >= 1) and (.L <= 2)) | map({late12: (.[0].T >= 3000 and .[0].L >= 1 and .[0].L <= 2)} + summ)), by_mkt_late: ($F | map(select(.T >= 3000)) | group_by(.m + "_" + .sd) | map({c: (.[0].m + "_" + .[0].sd)} + summ)), by_gap: ($F | group_by(if .p - .a > 0.03 then "model_hi" elif .a - .p > 0.03 then "model_lo" else "agree" end) | map({g: (if .[0].p - .[0].a > 0.03 then "model_hi" elif .[0].a - .[0].p > 0.03 then "model_lo" else "agree" end)} + summ)), by_age: ($F | group_by(.age > 60) | map({stale60: (.[0].age > 60)} + summ))}' O/kq622.jsonl > O/res_L3_kalshi_live.json
```
"First observation" groups by ticker + side + 5-minute block of T and takes the first row in file order (CLA-075 rows are time-ordered within a ticker).

### res_L4_kalshi_no_distance.json
```
jq -s -c 'def cs(f): <as above>; [.[] | select(.T >= 2400 and .na != null and .nb != null) | . + {dist: (if .m == "SPREAD" then (.k - .s) else (.k - .tot) end), a: .na, mid: ((.na + .nb) / 2), pn: (1 - .p), yn: (1 - .y)} | select(.a >= 0.80 and .a <= 0.99)] | group_by(.tk + ((.T / 300) | floor | tostring)) | map(first) | group_by([.m, (if .dist < 1 then "d<1" elif .dist < 2 then "d1-2" else "d2+" end), (if .T >= 3000 then "late" else "P3early" end)]) | map({c: (.[0].m + "|" + (if .[0].dist < 1 then "d<1" elif .[0].dist < 2 then "d1-2" else "d2+" end) + "|" + (if .[0].T >= 3000 then "late" else "P3early" end)), n: length, games: (map(.e) | unique | length), ask: ((map(.a) | add) / length * 1000 | round / 10), model: ((map(.pn) | add) / length * 1000 | round / 10), hit: ((map(.yn) | add) / length * 1000 | round / 10), r_ask: cs(.yn - .a)})' O/kq622.jsonl > O/res_L4_kalshi_no_distance.json
```

### res_T1_stale_hazard.json
```
jq -s -c 'map(select(.T >= 3240)) | group_by(.g) | map(sort_by(.T) | . as $R | range(0; length) as $i | $R[$i] as $r | (if $r.h >= $r.a then ($r.h - $r.a) else ($r.a - $r.h) end) as $L | select($L >= 1 and $L <= 2) | ([$R[] | select(.T == $r.T + 60)] | first) as $n1 | ([$R[] | select(.T == $r.T + 120)] | first) as $n2 | {T: $r.T, L: $L, c60: (if $n1 == null then null else (($n1.h + $n1.a) > ($r.h + $r.a)) end), c120: (if $n2 == null then null else (($n2.h + $n2.a) > ($r.h + $r.a)) end), en60: (if $n1 == null then null else (($n1.reh + $n1.rea) < ($r.reh + $r.rea)) end)}) | map(select(.c60 != null)) | group_by([(if .T >= 3420 then "57-59" else "54-57" end), .L]) | map({w: (if .[0].T >= 3420 then "57:00-59:00" else "54:00-56:59" end), L: .[0].L, n: length, p_goal_60s: ((map(select(.c60)) | length) / length * 1000 | round / 10), p_en_60s: ((map(select(.en60)) | length) / length * 1000 | round / 10), p_goal_120s: ((map(select(.c120 == true)) | length) / (map(select(.c120 != null)) | length) * 1000 | round / 10)})' O/st622.jsonl > O/res_T1_stale_hazard.json
```

### res_T2_pull_timing.json
```
jq -s -c 'map(select(.m55 != null) | ((.m55[0] - .m55[1])) as $m | (if $m > 0 then {L: $m, tp: .S.apA, lp: .S.hpA} elif $m < 0 then {L: (0 - $m), tp: .S.hpA, lp: .S.apA} else {L: 0, tp: ([.S.hpA, .S.apA] | max), lp: ([.S.hpA, .S.apA] | min)} end) + {d}) | map(select(.L <= 3)) | group_by(.L) | map({L: .[0].L, n: length, p_trailer_pulls: ((map(select(.tp > 0)) | length) / length * 1000 | round / 10), mean_pull_s_if_pulled: ((map(select(.tp > 0) | .tp) | if length > 0 then add / length else 0 end) | round), med_pull_s: (map(select(.tp > 0) | .tp) | sort | if length > 0 then .[length / 2 | floor] else null end), p90_pull_s: (map(select(.tp > 0) | .tp) | sort | if length > 0 then .[length * 0.9 | floor] else null end)})' R/CLA-158_scripts/en_games.jsonl > O/res_T2_pull_timing.json
```
L = 3 pools leads of 3 only (it is filtered `<= 3`, and the margin is taken at 55:00).

### g622.jsonl
```
cat R/CLA-339_scripts/gm339.jsonl R/CLA-343_scripts/g343.jsonl O/gl622.jsonl | jq -n -c 'reduce inputs as $r ({E: {}, G: {}, L: []}; if ($r | has("lo_r")) then (if $r.eid != null then .E[$r.eid | tostring] = ($r.gid | tostring) else . end) elif ($r | has("len")) then .G[$r.id | tostring] = $r else .L += [$r] end) | . as $S | .L | map(. as $l | ($S.E[$l.gid]) as $nid | ($S.G[$nid // "x"]) as $g | select($g != null and $l.phc != null and $l.pho != null) | ($l.phc >= 0.5) as $hf | {gid: $l.gid, nid: $nid, d: $l.d, h: $l.h, a: $l.a, pfc: (if $hf then $l.phc else 1 - $l.phc end), pfo: (if $hf then $l.pho else 1 - $l.pho end), fm: (if $hf then $g.hs - $g.vs else $g.vs - $g.hs end), fen: (if $hf then $g.he else $g.ve end), den: (if $hf then $g.ve else $g.he end), fpull: (if $hf then $g.hp else $g.vp end), dpull: (if $hf then $g.vp else $g.hp end), tot: ($g.hs + $g.vs), ou: $l.ou, ouo: $l.ouo, poc: $l.pov_c, poo: $l.pov_o, so: $g.so, chk: (($g.hs == $l.hs) and ($g.vs == $l.as_))}) | .[]' > O/g622.jsonl
```
Note: the favourite is the close favourite, and `pfo` is that same team's open probability (it can be below 0.5 if the favourite flipped).

### Shared logistic helpers (S1, N1)
```
def inv: length as $n | [range(0; $n) as $i | .[$i] + [range(0; $n) as $j | if $i == $j then 1 else 0 end]] | reduce range(0; $n) as $c (.; (.[$c][$c]) as $p | .[$c] = (.[$c] | map(. / $p)) | . as $M | reduce range(0; $n) as $r (.; if $r == $c then . else (.[$r][$c]) as $f | .[$r] = ([.[$r], $M[$c]] | transpose | map(.[0] - $f * .[1])) end)) | map(.[$n:]); def pr($b): map(. as $r | ([$r.x, $b] | transpose | map(.[0] * .[1]) | add) as $z | $r + {p: (1 / (1 + ((0 - $z) | exp)))}); def hess($Q): ($Q[0].x | length) as $k | [range(0; $k) as $i | [range(0; $k) as $j | ($Q | map(.p * (1 - .p) * .x[$i] * .x[$j]) | add)]]; def fit: . as $R | ($R[0].x | length) as $k | (reduce range(0; 25) as $it ([range(0; $k) | 0]; . as $b | ($R | pr($b)) as $Q | ([range(0; $k) as $i | ($Q | map((.y - .p) * .x[$i]) | add)]) as $g | (hess($Q) | inv) as $Hi | [range(0; $k) as $i | $b[$i] + ([$Hi[$i], $g] | transpose | map(.[0] * .[1]) | add)])) as $b | (hess($R | pr($b)) | inv) as $Hi | {b: ..., se/z: sqrt(diag(Hi)), n}; def lg: (. / (1 - .)) | log;
```

### res_S1_steam.json
```
jq -s -c '<helpers>; . as $G | [["fav_win","ml"],["fav_by2","ml"],["fav_by3","ml"],["fav_en","ml"],["dog_en","ml"],["any_en","ml"],["over_close","tot"]] | map(. as $o | ($G | map(. as $g | (<outcome by $o[0]: fm>0, fm>=2, fm>=3, fen>0, den>0, fen+den>0, tot>ou>) as $y | if $o[1] == "ml" then {d: $g.d, x: [1, ($g.pfc | lg), (($g.pfc - $g.pfo) * 10)], y: (if $y then 1 else 0 end), mv: ($g.pfc - $g.pfo)} else (if $g.ou == $g.ouo and $g.poc != null and $g.poo != null then {d: $g.d, x: [1, ($g.poc | lg), (($g.poc - $g.poo) * 10)], y: (if $y then 1 else 0 end), mv: ($g.poc - $g.poo)} else empty end) end)) as $R | {o: $o[0], all: ($R | fit), early: ($R | map(select(.d < "2026-12-01")) | fit), late: ($R | map(select(.d >= "2026-12-01")) | fit), buckets: <mv >= 0.02 toward, <= -0.02 away, else flat; n and outcome rate>}) | .[]' O/g622.jsonl > O/res_S1_steam.json
```

### res_S3_mlsteam_totals.json
```
jq -s -c 'map(select(.ou != null)) | group_by(<ML steam bucket ±0.02>) | map({b, n, over_close: tot > ou rate, p_over_close_mkt: mean(poc // 0.5), fav_by2, pfc, tot_ge6, any_en, early/late over_close split at 2026-12-01})' O/g622.jsonl > O/res_S3_mlsteam_totals.json
```

### res_S2_placed_gameline_steam.json
```
cat O/g622.jsonl R/CLA-437_scripts/legs437_uniq.jsonl | jq -n -c 'def cs(f): <game-clustered on .gk>; def mon: ["JAN",...,"DEC"][(.[5:7] | tonumber) - 1]; reduce inputs as $r ({G: {}, L: []}; if ($r | has("pfc")) then ($r.d[2:4] + ($r.d | mon) + $r.d[8:10]) as $dk | .G[$dk + $r.a + $r.h] = $r | .G[$dk + $r.h + $r.a] = $r else .L += [$r] end) | . as $S | .L | map(select(.fam != "AST" and .fam != "PTS" and .fam != "GOAL" and .fam != "SOG")) | {fams: <join coverage by fam_side>, cells: (map(. as $l | ($S.G[$l.gk]) as $g | select($g != null and $l.ask != null) | $l + {mv: ($g.pfc - $g.pfo)}) | group_by(.fam + "_" + .side) | map({f, n, games, ask, hit, r: cs(.y - .ask), by_mv: <toward_fav / flat / away_fav at ±0.02 with n, games, ask, hit, r, en_made = count(y == 0 and ycf == true)>}))}' > O/res_S2_placed_gameline_steam.json
```

### res_N1_goalie_news.json
```
cat R/CLA-060_scripts/gctx.jsonl O/gl622.jsonl O/g622.jsonl | jq -n -c '<helpers>; reduce inputs as $r ({X: {}, P: {}, G: []}; if ($r | has("ctx")) then .X["\($r.gid)_\($r.t)"] = $r elif ($r | has("pho")) then .P[$r.gid] = $r.phc else .G += [$r] end) | . as $S | .G | map(. as $g | ($S.P[$g.gid] >= 0.5) as $hf | (if $hf then $g.h else $g.a end) as $ft | (if $hf then $g.a else $g.h end) as $dt | ($S.X["\($g.nid)_\($ft)"]) as $xf | ($S.X["\($g.nid)_\($dt)"]) as $xd | select($xf != null and $xd != null) | $g + {fbk: (if $xf.isn1 then 0 else 1 end), dbk: (if $xd.isn1 then 0 else 1 end)}) | . as $G | {n, fbk, dbk, fits: (5 outcomes; x = [1, logit pfc, fbk, dbk]), cells: group_by([fbk, dbk]) with n, pfc, win, by3, fen}' > O/res_N1_goalie_news.json
```

### res_P1_star_floor_rescue.json
```
cat R/CLA-613_scripts/asof2.jsonl R/CLA-248_scripts/stage1c_espn_goals.jsonl | jq -n -c 'def nk: ascii_downcase | gsub("[^a-z]"; ""); reduce inputs as $r ({S: {}, G: []}; if ($r | has("E")) then .G += [$r] else (if ($r.pn // 0) >= 10 then .S["\($r.gid)_\($r.t)"] += [{k: ($r.nm | nk), ppg: (($r.pg + $r.ppa) / $r.pn), pos: $r.pos}] else . end) end) | . as $X | .G | map(. as $g | ["h", "a"][] as $sd | (if $sd == "h" then $g.h else $g.a end) as $tm | ($X.S["\($g.espn)_\($tm)"] // [] | sort_by(0 - .ppg) | .[0:2]) as $stars | select(($stars | length) == 2) | ([$g.E[] | select(.per < 3 or (.per == 3 and .sec <= 900))]) as $pre | ([$pre[] | select(.sd == $sd)] | length) as $gf | ([$pre[] | select(.sd != $sd)] | length) as $ga | ([$g.E[] | select(.sd == $sd and ((.per == 3 and .sec > 900) or .per == 4))]) as $post | $stars[] | . as $st | select([$pre[] | select(.sd == $sd and (.names | index([$st.k]) != null))] | length == 0) | {d: $g.d, e: $g.espn, tm: $tm, k: $st.k, ppg: $st.ppg, pos: $st.pos, st: ($gf - $ga), tgoal: (($post | map(select(.per == 3)) | length) > 0), resc: (([$post[] | select(.names | index([$st.k]) != null)] | length) > 0), resc_reg: (([$post[] | select(.per == 3 and (.names | index([$st.k]) != null))] | length) > 0), en_resc: (([$post[] | select(.en and (.names | index([$st.k]) != null))] | length) > 0)}) | group_by(<state: trail2+, trail1, tied, lead1, lead2+>) | map({state, n, games, ppg, team_scores_reg, star_point_reg, star_point_incl_ot, via_en})' > O/res_P1_star_floor_rescue.json
```
Programs shown with `<…>` were run in full inline; the elided parts are exactly the expressions listed in the report tables. The fully verbatim bodies of L1, L2, L3, T1, T2, gl622, st622, wf622, kq622, g622 and P1's extraction are above.

## Traps found

- `research/forward_tracker/log.jsonl` holds **only `player_points`** for NHL (12,292 rows), with no spread, total or in-play rows. The only in-game NHL game-line quotes are CLA-075's Dec 9–13 `kq_join.jsonl`.
- ESPN `pickcenter[0].moneyline.{home,away}.{open,close}.odds` and `.total.{over,under}.{open,close}.{line,odds}` give DraftKings open and close. `homeTeamOdds.moneyLine` is the close only.
- Kalshi ticker game keys (`26DEC08SEASJ`) use the same team codes as ESPN abbreviations. Match both orders (away+home and home+away).
- In st622, `rxh`/`rxa` are null for the 11 ESPN-only games (Dec 23–26), because there is no six-on-five label.
