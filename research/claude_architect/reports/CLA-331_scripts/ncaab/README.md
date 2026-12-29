# CLA-331 scripts / ncaab: NCAAB foul-trouble twin (mechanism only)

Built 2026-12-27, 4:12 to 4:20 PM PT, by a fork of the CLA-331 worker. Research only. Every program below ran as an inline one-line `jq` program (Python and `jq -f` are refused in this runner). Source: `data/cbb/summaries/*.json` (ESPN men's college basketball summaries, 2026-27). No SQLite file, parquet file or network source was opened; no production file was read or changed; nothing was committed.

**Holdout.** The summaries folder already holds games of the Dec 27 slate. Stage A wrote them (107 rows), and they were removed from `pg_ncaab.jsonl` before anything was computed. No number here uses a game on or after the 2026-12-27 slate; the newest slate used is 2026-12-23 (there were no games on Dec 24 to 26).

## Files

| File | Rows | Content |
|---|---:|---|
| `pg_ncaab.jsonl` | 61,123 | Stage A. One row per player with minutes in a final game. 2,755 games, 53 slates, 2026-11-01 to 2026-12-23 |
| `asof_ncaab.jsonl` | 61,123 | Stage B. Each row plus event fields and strictly-earlier features under `a` |
| `out_abc.json` | 1 | Event rates, minutes and points change by realised class (regular starters) |
| `out_d.json` | 1 | As-of flag test (flag = shrunk first-half-trouble rate in the top quintile) |
| `out_d2.json` | 1 | Same with an as-of starter definition; synthetic floor hit by realised class |
| `out_e.json` | 1 | Same-game pair dependence of the event |

### Stage A row

`g` ESPN event id, `dt` tip (UTC), `slate` (date of tip minus 10 h), `t` team id, `opp`, `ha`, `id` athlete id, `nm`, `pos`, `st` (1 = started), `min`, `pf` (box fouls), `pts`, `reb`; from play-by-play: `fh` personal fouls in the first half, `fha` personal plus technical fouls in the first half, `pbf` personal fouls in the game, `pbfa` personal plus technical; `np` plays in the game, `ot` (any period after the second), `ej` (box ejected flag, never true in this season's files).

### Stage B additions

`hpb` true when the game's play-by-play has at least one foul with a named player (2,749 of 2,759 games before the holdout cut; ten games have no plays). Events: `e2` = `fha >= 2`, `e3` = `fha >= 3` (both null without play-by-play), `f4` = box fouls 4+, `dq` = box fouls 5+.

`a` (all from slates strictly before the row's slate): `n` earlier games, `n2` earlier games with play-by-play, `b10` mean minutes of the last 10 (null under 5 games), `sr10` start rate of the last 10, `pm` expanding points mean, `rm` rebounds mean, `e2r` raw e2 rate, `e2s` = (e2 games + 10 x L) / (n2 + 10), `pf40` fouls per 40 minutes, `L` league e2 rate among starters on earlier slates (seeded with 6 events in 50 pseudo-rows; 0.25 by late November).

## Checks

| Check | Value |
|---|---|
| Rows / games / slates before the holdout cut | 61,230 / 2,759 / 54 |
| Rows after dropping the Dec 27 slate | 61,123 |
| Play-by-play fouls equal the box, personal only | 60,357 of 61,230 rows |
| Play-by-play fouls equal the box, personal plus technical | 60,936 of 61,230 rows (99.5%); 96,411 of 96,739 fouls |
| Foul play types seen | `PersonalFoul`, `Technical Foul`; every one names the player in `participants[0]` (sample of ten games) |
| Regular-starter rows (started, `b10 >= 24`, `n >= 8`) | 6,092; with play-by-play 6,075; regulation only 5,776; 1,376 players, 1,176 games, 30 slates (Nov 23 to Dec 23) |

The box `fouls` column counts technicals, so the event uses `fha`. Box minutes are whole numbers. First-half minutes were not measured.

## Programs (paste the body inside single quotes; `OUT` = this folder)

Stage A: `cat data/cbb/summaries/*.json | jq -c '<body>' > OUT/pg_ncaab.jsonl`

```
select(.header.competitions[0].status.type.name == "STATUS_FINAL") | .header.id as $g | (.header.competitions[0].date) as $dt | ((($dt | .[0:16]) + ":00Z" | fromdateiso8601) - 36000 | todate | .[0:10]) as $sl | (.header.competitions[0].competitors | map({key: .team.id, value: .homeAway}) | from_entries) as $ha | ([(.plays // [])[] | .period.number] | max // 2) as $maxp | (reduce ((.plays // [])[] | select((.type.text // "") | test("Foul")) | select(.participants[0].athlete.id != null)) as $p ({}; ($p.participants[0].athlete.id) as $a | .[$a] = ((.[$a] // {fp: 0, fa: 0, tp: 0, ta: 0}) | (if $p.type.text == "PersonalFoul" then .tp += 1 else . end) | .ta += 1 | (if ($p.period.number // 1) == 1 then ((if $p.type.text == "PersonalFoul" then .fp += 1 else . end) | .fa += 1) else . end)))) as $F | ((.plays // []) | length) as $np | (.boxscore.players // [])[] | .team.id as $t | ((.statistics[0] // {}) as $st | ($st.keys // []) as $k | ($k | index("minutes")) as $im | ($k | index("points")) as $ip | ($k | index("rebounds")) as $ir | ($k | index("fouls")) as $ipf | ($st.athletes // [])[] | select((.didNotPlay // false) | not) | .stats as $v | select(($v | length) > 0 and $im != null) | ($v[$im] | tonumber? // 0) as $min | select($min > 0) | ($v[$ipf] | tonumber? // 0) as $pf | ($F[.athlete.id] // {fp: 0, fa: 0, tp: 0, ta: 0}) as $f | {g: $g, dt: $dt, slate: $sl, t: $t, opp: ($ha | keys | map(select(. != $t)) | .[0]), ha: $ha[$t], id: .athlete.id, nm: .athlete.displayName, pos: (.athlete.position.abbreviation // null), st: (if .starter then 1 else 0 end), min: $min, pf: $pf, pts: ($v[$ip] | tonumber? // 0), reb: ($v[$ir] | tonumber? // 0), fh: $f.fp, fha: $f.fa, pbf: $f.tp, pbfa: $f.ta, np: $np, ot: ($maxp > 2), ej: (.ejected // false)})
```

Holdout cut (run straight after stage A, then `mv` over the original): `jq -c 'select(.slate < "2026-12-27")' OUT/pg_ncaab.jsonl`

Stage B: `jq -s -c '<body>' OUT/pg_ncaab.jsonl > OUT/asof_ncaab.jsonl`

```
unique_by([.g, .id]) | (group_by(.g) | map({key: .[0].g, value: ((map(.pbfa) | add) > 0)}) | from_entries) as $H | map(. + {hpb: $H[.g]} | . + {e2: (if .hpb then (.fha >= 2) else null end), e3: (if .hpb then (.fha >= 3) else null end), f4: (.pf >= 4), dq: (.pf >= 5)}) | group_by(.slate) | reduce .[] as $G ({pl: {}, N: 50, E: 6, out: []}; (.E / .N) as $L | .pl as $P | .out += ($G | map(. as $r | ($P[$r.id] // {n: 0, n2: 0, e2c: 0, ms: [], ss: [], ps: 0, rs: 0, pfs: 0, mns: 0}) as $h | $r + {a: {n: $h.n, n2: $h.n2, b10: (if $h.n >= 5 then (($h.ms | add) / ($h.ms | length)) else null end), sr10: (if $h.n >= 5 then (($h.ss | add) / ($h.ss | length)) else null end), pm: (if $h.n > 0 then ($h.ps / $h.n) else null end), rm: (if $h.n > 0 then ($h.rs / $h.n) else null end), e2r: (if $h.n2 > 0 then ($h.e2c / $h.n2) else null end), e2s: (($h.e2c + 10 * $L) / ($h.n2 + 10)), pf40: (if $h.mns > 0 then (40 * $h.pfs / $h.mns) else null end), L: $L}})) | reduce $G[] as $r (.; .pl[$r.id] = ((.pl[$r.id] // {n: 0, n2: 0, e2c: 0, ms: [], ss: [], ps: 0, rs: 0, pfs: 0, mns: 0}) | .n += 1 | .ms = ((.ms + [$r.min]) | if length > 10 then .[1:] else . end) | .ss = ((.ss + [$r.st]) | if length > 10 then .[1:] else . end) | .ps += $r.pts | .rs += $r.reb | .pfs += $r.pf | .mns += $r.min | (if $r.hpb then (.n2 += 1 | .e2c += (if $r.e2 then 1 else 0 end)) else . end)) | (if ($r.hpb and $r.st == 1) then (.N += 1 | .E += (if $r.e2 then 1 else 0 end)) else . end))) | .out[]
```

Shared definitions used by the analysis passes (`jq -s -c` on `asof_ncaab.jsonl`):

```
def RS: (.st == 1 and .a.b10 != null and .a.b10 >= 24 and .a.n >= 8);
def q($p): sort | .[((length - 1) * $p | floor)];
def b(c): if c then 1 else 0 end;
def dck(fl; v): (map(select(fl)) | length) as $n1 | (map(select(fl | not)) | length) as $n0 | ((map(select(fl)) | map(v) | add) / $n1) as $m1 | ((map(select(fl | not)) | map(v) | add) / $n0) as $m0 | (group_by(.slate) | map(map(if fl then ((v - $m1) / $n1) else (0 - ((v - $m0) / $n0)) end) | add)) as $d | ($d | length) as $C | {n1: $n1, n0: $n0, m1: $m1, m0: $m0, diff: ($m1 - $m0), se: (($d | map(. * .) | add) * $C / ($C - 1) | sqrt), C: $C};
```

`dck` is the flagged-minus-unflagged difference in the mean of `v` with a slate-clustered standard error (30 clusters).

Pass (a)(b)(c) -> `out_abc.json`. Rates on regular starters; minutes and points changes on regulation games only; each class is contrasted with `none` (no e2 and fewer than 4 fouls).

```
def sm(v): (map(v)) as $x | {n: length, mean: (($x | add) / length), p10: ($x | q(0.1)), le6: (($x | map(select(. <= (0 - 6))) | length) / length), le10: (($x | map(select(. <= (0 - 10))) | length) / length)};
def cls: {none: map(select((.e2 | not) and (.f4 | not))), e2: map(select(.e2)), e2x: map(select(.fha == 2)), e3: map(select(.e3)), e2nf4: map(select(.e2 and (.f4 | not))), f4: map(select(.f4)), f4ne2: map(select(.f4 and (.e2 | not))), dq: map(select(.dq))};
def tab(v): cls | map_values(sm(v));
def ctr(v): . as $A | {e2: ($A | map(select(.e2 or ((.e2 | not) and (.f4 | not)))) | dck(.e2; v)), e3: ($A | map(select(.e3 or ((.e2 | not) and (.f4 | not)))) | dck(.e3; v)), e2nf4: ($A | map(select((.f4 | not))) | dck(.e2; v)), f4: ($A | map(select(.f4 or (.e2 | not))) | dck(.f4; v)), dq: ($A | map(select(.dq or ((.e2 | not) and (.f4 | not)))) | dck(.dq; v))};
map(select(RS)) as $R | ($R | map(select(.hpb))) as $B | ($B | map(select(.ot | not))) as $N | {a: {n_rs: ($R | length), n_pbp: ($B | length), n_reg: ($N | length), slates: ($B | map(.slate) | unique | length), first: ($B | map(.slate) | min), last: ($B | map(.slate) | max), players: ($B | map(.id) | unique | length), games: ($B | map(.g) | unique | length), e2n: ($B | map(select(.e2)) | length), e2: (($B | map(select(.e2)) | length) / ($B | length)), e3n: ($B | map(select(.e3)) | length), e3: (($B | map(select(.e3)) | length) / ($B | length)), f4n: ($R | map(select(.f4)) | length), f4: (($R | map(select(.f4)) | length) / ($R | length)), dqn: ($R | map(select(.dq)) | length), dq: (($R | map(select(.dq)) | length) / ($R | length)), f4_given_e2: (($B | map(select(.e2 and .f4)) | length) / ($B | map(select(.e2)) | length)), f4_given_no_e2: (($B | map(select((.e2 | not) and .f4)) | length) / ($B | map(select(.e2 | not)) | length)), dq_given_e2: (($B | map(select(.e2 and .dq)) | length) / ($B | map(select(.e2)) | length)), dq_given_no_e2: (($B | map(select((.e2 | not) and .dq)) | length) / ($B | map(select(.e2 | not)) | length))}, b_min: ($N | tab(.min - .a.b10)), b_ctr: ($N | ctr(.min - .a.b10)), c_pts: ($N | tab(.pts - .a.pm)), c_ctr: ($N | ctr(.pts - .a.pm))}
```

Pass (d) -> `out_d.json`. Population: regular starters with play-by-play and `a.n2 >= 8`. The cut for a slate is the 80th percentile of `e2s` over rows on earlier slates (the slate's own 80th percentile while fewer than 200 earlier rows exist), so the flag uses nothing from the scored slate onward.

```
map(select(RS and .hpb and .a.n2 >= 8)) as $R | ($R | map(.slate) | unique) as $D | [$D[] as $s | ($R | map(select(.slate < $s)) | map(.a.e2s)) as $prev | ($R | map(select(.slate == $s))) as $cur | (if ($prev | length) >= 200 then ($prev | q(0.8)) else ($cur | map(.a.e2s) | q(0.8)) end) as $cut | $cur[] | . + {cut: $cut, fl: (.a.e2s >= $cut), rung: ((0.5 * .a.pm) | floor)}] as $T | ($T | map(select(.rung >= 2))) as $F | {n: ($T | length), slates: ($D | length), first: $D[0], last: ($D | last), cut_first: $T[0].cut, cut_last: ($T | last | .cut), flagged_share: (($T | map(select(.fl)) | length) / ($T | length)), ctx: {b10: ($T | dck(.fl; .a.b10)), pm: ($T | dck(.fl; .a.pm)), pf40: ($T | dck(.fl; .a.pf40)), e2s: ($T | dck(.fl; .a.e2s))}, e2: ($T | dck(.fl; b(.e2))), e3: ($T | dck(.fl; b(.e3))), f4: ($T | dck(.fl; b(.f4))), dq: ($T | dck(.fl; b(.dq))), short6: ($T | dck(.fl; b((.min - .a.b10) <= (0 - 6)))), short10: ($T | dck(.fl; b((.min - .a.b10) <= (0 - 10)))), dmin: ($T | dck(.fl; (.min - .a.b10))), floor_all: ($F | dck(.fl; b(.pts >= .rung))), floor_pm_lt10: ($F | map(select(.a.pm < 10)) | dck(.fl; b(.pts >= .rung))), floor_pm_10_15: ($F | map(select(.a.pm >= 10 and .a.pm < 15)) | dck(.fl; b(.pts >= .rung))), floor_pm_15p: ($F | map(select(.a.pm >= 15)) | dck(.fl; b(.pts >= .rung))), dpts: ($T | dck(.fl; (.pts - .a.pm)))}
```

Pass (d2) -> `out_d2.json`. `asof_starter` replaces "started tonight" with `a.sr10 >= 0.7`; `floor_by_class` is the synthetic floor hit rate by realised class against `none`.

```
def flg: . as $R | ($R | map(.slate) | unique) as $D | [$D[] as $s | ($R | map(select(.slate < $s)) | map(.a.e2s)) as $prev | ($R | map(select(.slate == $s))) as $cur | (if ($prev | length) >= 200 then ($prev | q(0.8)) else ($cur | map(.a.e2s) | q(0.8)) end) as $cut | $cur[] | . + {cut: $cut, fl: (.a.e2s >= $cut), rung: ((0.5 * .a.pm) | floor)}];
(map(select(.a.sr10 != null and .a.sr10 >= 0.7 and .a.b10 != null and .a.b10 >= 24 and .a.n >= 8 and .hpb and .a.n2 >= 8)) | flg) as $A | (map(select(.st == 1 and .a.b10 != null and .a.b10 >= 24 and .a.n >= 8 and .hpb and .a.n2 >= 8)) | flg | map(select(.rung >= 2))) as $F | {asof_starter: {n: ($A | length), started_tonight: (($A | map(select(.st == 1)) | length) / ($A | length)), e2: ($A | dck(.fl; b(.e2))), short6: ($A | dck(.fl; b((.min - .a.b10) <= (0 - 6)))), floor: ($A | map(select(.rung >= 2)) | dck(.fl; b(.pts >= .rung)))}, floor_by_class: {n: ($F | length), rate: (($F | map(b(.pts >= .rung)) | add) / ($F | length)), e2: ($F | map(select(.e2 or ((.e2 | not) and (.f4 | not)))) | dck(.e2; b(.pts >= .rung))), e3: ($F | map(select(.e3 or ((.e2 | not) and (.f4 | not)))) | dck(.e3; b(.pts >= .rung))), f4: ($F | map(select(.f4 or (.e2 | not))) | dck(.f4; b(.pts >= .rung))), dq: ($F | map(select(.dq or ((.e2 | not) and (.f4 | not)))) | dck(.dq; b(.pts >= .rung)))}}
```

Pass (e) -> `out_e.json`. Pairs of regular starters in the same game; statistic (xi - p)(xj - p) / (p(1 - p)) with p the pooled event rate; standard error clustered by game.

```
map(select(RS and .hpb)) as $B | (($B | map(if .e2 then 1 else 0 end) | add) / ($B | length)) as $p | ($B | group_by(.g) | map(. as $G | [range(0; $G | length) as $i | range($i + 1; $G | length) as $j | {same: ($G[$i].t == $G[$j].t), xi: (if $G[$i].e2 then 1 else 0 end), xj: (if $G[$j].e2 then 1 else 0 end)}])) as $PG | def res(f): ($PG | map(map(select(f))) | map(select(length > 0)) | map({n: length, s: (map((.xi - $p) * (.xj - $p) / ($p * (1 - $p))) | add), both: (map(select(.xi == 1 and .xj == 1)) | length), one: (map(select(.xi + .xj == 1)) | length)})) as $g | ($g | map(.n) | add) as $n | (($g | map(.s) | add) / $n) as $r | ($g | length) as $C | {pairs: $n, games: $C, r: $r, se: ((($g | map((.s - $r * .n) | . * .) | add) * $C / ($C - 1) | sqrt) / $n), both: ($g | map(.both) | add), one: ($g | map(.one) | add), exp_both: ($n * $p * $p)}; {p: $p, n: ($B | length), games: ($B | map(.g) | unique | length), team: res(.same), opp: res(.same | not)}
```

## Caveats

- One partial season, 30 scored slates (Nov 23 to Dec 23). The first three weeks only build history.
- "Regular starter" uses tonight's starter flag, which is known only when lineups post. The `a.sr10 >= 0.7` variant in `out_d2.json` is fully as-of and gives the same picture.
- Only players who played appear, so absences are not modelled.
- The synthetic floor (half the as-of points mean) is not a market rung and has no price. Flagged and unflagged players differ in fouls per 40 (3.8 against 2.7) and slightly in minutes; the floor contrast is not adjusted for that beyond the three points-mean bands.
- The 4+ fouls class without first-half trouble shows more minutes than baseline: players who stay on the floor collect fouls. Read `f4` and `dq` rows as mixed cause and effect.
- The pair statistic centres on the pooled rate, so team-level foul styles push the teammate figure up slightly; it is still zero within error.
- No real NCAAB legs or quotes were joined. NCAAB legs stay off live tickets under the standing order.
