# CLA-638 scripts: live and sharp-market integration, by series, Dec 26 (tight liquidity)

Claude Architect worker 6, Dec 28, 2026, 06:02 to about 06:40 AM PT. Research only.

- Every number in the report came from single-line inline `jq` programs. The Python file `cla638_live_gate.py` is a port of the gate logic and **has not been executed** (this runner refuses `python3`).
- No SQLite database, `-wal`/`-shm` file, parquet file or protected app was opened. No order or RFQ was created.
- Holdout: only legs with a start time on or before Dec 26, 2026 (`"2026-12-27" > .tip[0:10]`). The in-game file covers Dec 9 to 14.

Run from `/workspace/master-betting/research/claude_architect/reports` unless a path is absolute. `S` = `CLA-638_scripts`.

## Files

| File | Rows | What it is |
|---|---:|---|
| `q_slim.jsonl` | 220,855 | Every pre-tip tracker quote for starts through Dec 26 (leg, ESPN game id, tip, quote time, ask, bid, injury label, projected minutes) |
| `path.jsonl` | 32,773 | One row per leg: last quote (`aL,bL,wL,ldL`), last quote at least 180 min before tip (`aE,bE,wE,ldE`), first quote, max width, count of tight-to-wide flickers `nfl`, first and last injury label and projected minutes |
| `j638.jsonl` | 32,368 | `path.jsonl` joined to the graded tracker panel `CLA-264_scripts/panel_cls.jsonl` (result `y`, series, side, quote class). Check: ask mismatch 0, class mismatch 0 |
| `dk_join.jsonl` | 12,653 | In-band NBA prop and NCAAB total legs joined to DraftKings open/close totals in `CLA-113_scripts/games_{nba,ncaab}.jsonl`; `ag` = close minus open total signed against the leg |
| `placed_drift.jsonl` | 2,614 | Unique placed legs (`CLA-453_scripts/legs453.jsonl`) with placement mid, tracker last pre-tip mid, drift in cents and placement lead time |
| `live_sides.jsonl` | 9,241 | In-game Kalshi spread/total rung sides with ask 80–98c (`CLA-075_scripts/kq_join.jsonl`, Dec 9–14, 52 games), width class, mid, game state, tape staleness, outcome |
| `p1_live_width.json` … `p10b_live_game_level95.json` | | Analysis outputs (see table below) |
| `shadow_cla638_dec26.jsonl` | 1,265 | Shadow rows for the Dec 26 tracker slate, schema `cla638.series_live_sharp.v1` |
| `cla638_live_gate.py` | | Unexecuted Python port of the gate |

## Programs

### Stage 1: slim pre-tip quotes

```
grep -h '"tip":"2026-12-' /workspace/master-betting/research/forward_tracker/log.jsonl | jq -c 'select(.leg != null and .ask != null and .tip != null and .logged_at != null) | select("2026-12-27" > .tip[0:10] and .tip[0:19] > .logged_at[0:19]) | {l: .leg, g: .game_id, tip: .tip[0:19], t: .logged_at[0:19], a: .ask, b: .bid, inj: .injury, pm: .proj_min, sp: .sport, mk: .market}' > S/q_slim.jsonl
```

Both `tip` and `logged_at` carry the Pacific offset, so string comparison is safe. No row in the Dec 26 tracker slate is logged after the tip (4,817 NBA and 1,337 NHL Dec 26 rows, all pre-game), so the tracker holds no in-game prop quotes.

### Stage 2: per-leg path

```
jq -s -c 'group_by(.l) | map(sort_by(.t) | ((.[0].tip + "Z")|fromdateiso8601) as $tp | map(. + {ld: (($tp - ((.t + "Z")|fromdateiso8601))/60|round), w: (if (.b != null and .b > 0) then (((.a - .b)*100)|round) else 99 end)}) | . as $q | (last) as $L | (map(select(.ld >= 180))|last) as $E | (first) as $F | {l: $L.l, g: $L.g, sp: $L.sp, mk: $L.mk, tip: $L.tip, nq: length, aL: $L.a, bL: $L.b, wL: $L.w, ldL: $L.ld, aE: $E.a, bE: $E.b, wE: $E.w, ldE: $E.ld, aF: $F.a, bF: $F.b, wF: $F.w, ldF: $F.ld, wmax: (map(.w)|max), nfl: ([range(1; length) as $i | select(5 > $q[$i-1].w and $q[$i].w >= 5)]|length), injF: $F.inj, injL: $L.inj, pmF: $F.pm, pmL: $L.pm}) | .[]' S/q_slim.jsonl > S/path.jsonl
```

### Stage 3: join to graded panel

```
cat CLA-264_scripts/panel_cls.jsonl S/path.jsonl | jq -c -n 'reduce inputs as $r ({P:{}, Q:[]}; if ($r|has("nq")) then .Q += [$r] else .P[$r.l] = $r end) | .P as $P | .Q[] | . as $q | ($P[$q.l]) as $p | select($p != null) | def qc($a; $b): (($b != null) and ($b > 0)) as $two | (if $two then ((($a - $b)*100)|round) else null end) as $w | (if ($two|not) then "NO_BID" elif ($a > 0.9801 or 0.7999 > $a) then "OUT_OF_BAND" elif 0.2999 > $b then "EMPTY_BOOK" elif $w >= 8 then "WIDE_BB" elif $w >= 5 then "WIDE_5_7" else "TIGHT" end); def md($a; $b): (if ($b != null and $b > 0) then (($a + $b)/2) else $a end); {l: $q.l, d: $p.d, se: $p.se, sd: $p.sd, sp: $p.sp, g: $p.g, eg: $q.g, ent: $p.ent, y: $p.y, a: $q.aL, b: $q.bL, mid: md($q.aL; $q.bL), w: $q.wL, qc: qc($q.aL; $q.bL), ld: $q.ldL, aE: $q.aE, midE: (if $q.aE != null then md($q.aE; $q.bE) else null end), qcE: (if $q.aE != null then qc($q.aE; $q.bE) else null end), ldE: $q.ldE, wmax: $q.wmax, nfl: $q.nfl, nq: $q.nq, injF: $q.injF, injL: $q.injL, pmF: $q.pmF, pmL: $q.pmL, pa: $p.a, pqc: $p.qc}' > S/j638.jsonl
```

Checks: 32,368 rows; ask mismatch against the panel 0; class mismatch 0; 27,844 legs have a quote at least 3 h before the start; 22 dates, last 2026-12-26.

### Shared statistic helper

`st(f)` over an array of legs, price field `f`: n, distinct games, hit rate, mean price, hit minus price (`gap`, points), game-clustered z (square root of the sum over games of the squared summed residual, divided by n), Brier.

```
def st(f): length as $n | (map(.g)|unique|length) as $ng | (map(.y)|add/$n) as $h | (map(f)|add/$n) as $pp | (map(.a)|add/$n) as $pa | ((group_by(.g) | map(map(.y - f)|add) | map(.*.)|add)|sqrt/$n) as $se | {n: $n, g: $ng, hit: ($h*1000|round/10), ask: ($pa*1000|round/10), p: ($pp*1000|round/10), gap: (($h-$pp)*1000|round/10), z: (if $se > 0 then (($h-$pp)/$se*100|round/100) else null end), brier: (map((.y-f)*(.y-f))|add/$n*10000|round/10000)};
```

### p2: pregame steam, transitions, quote age, news (`p2_pregame_path.json`)

```
jq -s -c '<st> map(select(.qc == "TIGHT" or .qc == "WIDE_5_7" or .qc == "WIDE_BB") | . + {wc: (if .qc == "TIGHT" then "T" else "W" end), mv: (if .midE == null then "noE" else (((.mid - .midE)*100)|round) as $m | (if $m > 1 then "UP2" elif -1 > $m then "DN2" else "FLAT" end) end), ab: (if .ld > 360 then "a>6h" elif .ld > 120 then "a2-6h" elif .ld > 30 then "a30-120" else "a<=30" end)}) as $A | {steam_mid: ($A|group_by([.wc,.mv])|map({k: [.[0].wc,.[0].mv]} + st(.mid))), steam_midE: ($A|map(select(.midE != null))|group_by([.wc,.mv])|map({k: [.[0].wc,.[0].mv]} + st(.midE))), steam_sport: (…group_by([.sp,.wc,.mv])…), trans: (qcE class T/W/X by last class), age: ($A|group_by([.wc,.ab])…), age_sport: (…), flick: (tight legs by nfl > 0), inj: (non-NCAAB, injF != injL), pm: (projected-minutes change of 3+)}' S/j638.jsonl
```

### p3: band entry and per-series steam (`p3_series_steam.json`)

```
jq -s -c 'def st(f): …; map(select(.midE != null and .a != null) | . + {wc: (if .qc == "TIGHT" then "T" elif (.qc == "WIDE_5_7" or .qc == "WIDE_BB") then "W" else "X" end), dmc: (((.mid - .midE)*100)|round)}) as $A | {entered_band: ($A|map(select(.wc != "X"))|group_by(if 0.80 > .midE then "rose_in" elif .midE > 0.98 then "fell_in" else "was_in" end)|…), entered_by_wc: (…), series_tight: ($A|map(select(.wc == "T"))|group_by([.se,.sd])|map({k: (.[0].se + ":" + .[0].sd), n_all: length, mv_share: …, dn: (map(select(-1 > .dmc))|if length > 29 then {last: st(.mid), early: st(.midE)} else {n: length} end), up: (… .dmc > 1 …)})), big_moves: (UP5 / DN5 / mid)}' S/j638.jsonl
```

### p4: DraftKings total move (`dk_join.jsonl`, `p4_dk_steam.json`)

```
cat CLA-113_scripts/games_nba.jsonl CLA-113_scripts/games_ncaab.jsonl S/j638.jsonl | jq -c -n 'reduce inputs as $r ({G:{}, L:[]}; if ($r|has("tc")) then .G[$r.g] = $r else (if ($r.se == "KXNCAAMBTOTAL" or $r.se == "KXNBAPTS" or $r.se == "KXNBAREB" or $r.se == "KXNBAAST" or $r.se == "KXNBA3PT") and ($r.qc == "TIGHT" or $r.qc == "WIDE_5_7" or $r.qc == "WIDE_BB") then .L += [$r] else . end) end) | .G as $G | .L[] | ($G[.eg]) as $x | select($x != null and $x.to != null and $x.tc != null) | (($x.tc - $x.to) * (if .sd == "no" then 1 else -1 end)) as $ag | {l, d, se, sd, sp, g, y, a, mid, midE, qc, ld, to: $x.to, tc: $x.tc, ag: $ag, dk: (if $ag >= 1.5 then "AGAINST" elif -1.5 >= $ag then "FOR" else "FLAT" end)}' > S/dk_join.jsonl
```

Summary: `group_by([.sp, T/W, .dk])` with `st(.mid)` and `st(.midE)`. The NBA game table ends before mid-December, so only 88 NBA games join.

### p5: walk-forward offsets (`p5_walkforward.json`)

Cell key `sport|T/W|UP2/FLAT/DN2`. For each test date from the sixth date on, the offset is the summed residual `y − mid` of all earlier dates divided by `(n + 200)`; the test probability is `mid + offset`, clamped to [0.01, 0.99]. `df` is the Brier change against the plain last mid; `de` is the Brier change of the last mid against the T−3h mid. t uses date clusters.

```
jq -s -c 'map(select((.qc == "TIGHT" or .qc == "WIDE_5_7" or .qc == "WIDE_BB") and .midE != null) | . + {k: (.sp + "|" + (if .qc == "TIGHT" then "T" else "W" end) + "|" + ((((.mid - .midE)*100)|round) as $m | if $m > 1 then "UP2" elif -1 > $m then "DN2" else "FLAT" end))}) as $A | ($A|map(.d)|unique) as $D | [range(5; $D|length) as $i | $D[$i] as $d | ($A|map(select($d > .d))|group_by(.k)|map({key: .[0].k, value: ((map(.y - .mid)|add)/(length + 200))})|from_entries) as $O | $A|map(select(.d == $d))|map(. as $r | (($O[$r.k] // 0) + $r.mid) as $p0 | ([[$p0, 0.99]|min, 0.01]|max) as $p | {d: $d, k: $r.k, off: ($O[$r.k] // 0), df: ((($r.y - $p)*($r.y - $p)) - (($r.y - $r.mid)*($r.y - $r.mid))), de: ((($r.y - $r.mid)*($r.y - $r.mid)) - (($r.y - $r.midE)*($r.y - $r.midE)))})] as $T | … ' S/j638.jsonl
```

### Live in-game panel (`live_sides.jsonl`) and p1, p6, p7, p10

```
jq -c '. as $r | [{s: "yes", a: .ya, b: .yb, y: (if .yes then 1 else 0 end)}, {s: "no", a: .na, b: .nb, y: (if .yes then 0 else 1 end)}][] | select(.a != null and .a > 0.7999 and 0.9801 > .a) | . as $x | (($x.b != null) and ($x.b > 0)) as $two | (if $two then ((($x.a - $x.b)*100)|round) else null end) as $w | (if ($two|not) then "NO_BID" elif 0.2999 > $x.b then "EMPTY_BOOK" elif $w >= 8 then "WIDE_BB" elif $w >= 5 then "WIDE_5_7" else "TIGHT" end) as $qc | {g: $r.e, l: $r.l, m: $r.m, tk: $r.tk, s: $x.s, t: $r.t, per: $r.per, sr: $r.sr, age: $r.age, lag: $r.lag, mm: $r.mm, a: $x.a, b: $x.b, w: $w, qc: $qc, mid: (if $two then (($x.a + $x.b)/2) else $x.a end), y: $x.y}' CLA-075_scripts/kq_join.jsonl > S/live_sides.jsonl
```

- p1: `group_by(.qc)`, `group_by([.l,.m,.qc])`, first observation per `tk:s`, tight by mid band, tight by tape state (`mm` true = "mismatch", `age > 120` s = "age>120s", else "fresh").
- p6/p7: time bucket `def tb: (if .per > (if .l == "nba" then 4 else 3 end) then "OT" elif .sr > (if .l == "nba" then 1440 else 1800 end) then "early" elif .sr > 600 then "middle" else "late" end);` (`sr` is regulation seconds left). p7 keeps the first observation per `tk:s` within a time bucket.
- p10/p10b: first observation per `tk:s:tb` at mid 90c+ (95c+), grouped by league and early versus later; expected games with a miss under full nesting (`max(1 − mid)` per game) and under independence (`1 − Π mid`).

### Shadow file and p8

```
jq -c 'select(.d == "2026-12-26") | ((if .midE == null then null else (((.mid - .midE)*100)|round) end)) as $s | {schema: "cla638.series_live_sharp.v1", slate_date: .d, leg: .l, series: .se, side: .sd, sport: .sp, game: .g, espn_game: .eg, ask: .a, bid: .b, mid: ((.mid*10000|round)/10000), width_c: .w, quote_class: .qc, quote_age_min: .ld, mid_t3h: (…), quote_age_t3h_min: .ldE, steam_c: $s, steam_class: (if $s == null then "NO_T3H_QUOTE" elif $s > 1 then "UP2" elif -1 > $s then "DN2" else "FLAT" end), band_entry: (…), width_flickers: .nfl, injury_first: .injF, injury_last: .injL, flags: [F1_NO_TWO_SIDED, OUT_OF_BAND, L3_WIDE_PRICE_AT_MID, L1_REQUOTE_AGE (ld > 30), L2_STEAM_RECHECK_FLOOR (|steam| 2c+), L4_NEWS_RECHECK (label changed), NCAAB_RESEARCH_ONLY], p_use: mid, action: (BLOCK if no two-sided quote, out of band or NCAAB; REQUOTE if age > 30; PRICE_AT_MID if wide; else OK), y: .y}' S/j638.jsonl > S/shadow_cla638_dec26.jsonl
```

p8 groups the in-band shadow rows by `action`, `steam_class`, quote age and `series:side` (stats clustered on `game`).

### Placed-leg drift (`placed_drift.jsonl`, p9)

```
cat S/path.jsonl CLA-453_scripts/legs453.jsonl | jq -c -n 'reduce inputs as $r ({J:{}, P:[]}; if ($r|has("nfl")) then .J[$r.l] = {mid: (if ($r.bL != null and $r.bL > 0) then (($r.aL + $r.bL)/2) else $r.aL end), tip: $r.tip, w: $r.wL, ld: $r.ldL, sp: $r.sp} else (if ($r.mid != null and $r.ts != null and $r.ts != "") then .P += [$r] else . end) end) | .J as $J | .P | sort_by(.ts) | unique_by(.tk + ":" + .sd) | .[] | ($J[.tk + ":" + .sd]) as $j | select($j != null and $j.tip != null) | {l: (.tk + ":" + .sd), d, se, sd, g: .game, ticket, qc, y, a, mid_place: .mid, ts: .ts[0:19], mid_last: $j.mid, w_last: $j.w, ld_last: $j.ld, tip: $j.tip, lead_place_min: ((((($j.tip + "Z")|fromdateiso8601) - ((.ts[0:19] + "Z")|fromdateiso8601))/60)|round), drift_c: ((($j.mid - .mid)*100)|round)}' > S/placed_drift.jsonl
```

p9 keeps legs placed before the start (2,420; 194 placed after the start are excluded) and groups them by placement lead time and by drift (UP2/FLAT/DN2), scoring the placement mid and the last pre-tip mid.

## Traps met

- `j638.jsonl` has no `tip` field; joins that need the start time must read `path.jsonl` (a first drift join returned 0 rows for this reason).
- An object field written as `x: (expr) as $v | …` fails with "unexpected as"; compute the value in a `def`.
- Projected minutes never change along a tracker path (`pmF == pmL` on every non-NCAAB in-band leg), so the tracker cannot show a minutes re-projection after news.
