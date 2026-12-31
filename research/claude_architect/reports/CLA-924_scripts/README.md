# CLA-924 helper files

Every number in the CLA-924 report came from inline `jq` (Python was refused in this runner). No SQLite database was opened. Sealed games (December 27, 2026 onward) are dropped by the `gameDate < "2026-12-27"` filter in program 1 and by the ticker date-token filter in program 4.

Paste each program between single quotes; none contains an apostrophe. `R` = `research/claude_architect/reports`, `O` = `R/CLA-924_scripts`.

## Files

| File | Rows | Content |
|---|---:|---|
| `box_raw924.jsonl` | 493 | First-pass box extract (goalie `[toi, goalsAgainst]` arrays). Not used downstream |
| `tg924.jsonl` | 493 | Per game before the shootout fix |
| `tg924b.jsonl` | 493 | Per game: `h`, `a`, final `H`/`A`, `L` game seconds, `ph`/`pa` own-goalie-pulled seconds, `eh`/`ea` empty-net goals for home/away, `so` |
| `asof924.jsonl` | 950 | Per team-game: strictly prior `xenf`, `xsix`, `xgf`, `sdif`, `n`/`on` prior game counts, realised `y` (`enfs`, `pull`, `engf`, `enga`, `mar`, `tot`) |
| `placed924.jsonl` | 1,932 | Placed NHL ticket-leg rows, December 1–26: `t`, `mk`, `side`, `d`, `aw`, `hm`, `tm`, `k`, `ask`, `y`, `combo`, `tag` |

## Golden values

- 493 box games, October 16 – December 26; 31 shootouts (`L >= 3900`); 187 empty-net goals; 173 games with at least one.
- Mean own-goalie-pulled seconds per team-game: 39.08.
- Empty-net goals equal CLA-622 `st622.jsonl` (rows with `T == 0`) in 475 of 482 joined games; the differences inspected are overtime winners not charged to a goalie.
- `asof924.jsonl`: 650 rows with `n >= 10 and on >= 10`; `xsix` tercile cuts over those rows 0.800372 and 1.101101; cuts frozen before December 1: 0.773635 and 1.131919.
- T2: 2,400 legs joined, 1,665 out of fold on 11 dates; NO 90c+ 360 legs, hit 94.4, mid 92.3.
- S924-1 (T2 out-of-fold NO legs, mid 0.85+, lowest `xsix` tercile with training-fold cuts): 246 legs, 50 games, 234 hits, mean mid 89.5, game-clustered z 3.07; other terciles 488 legs, 74 games, 441 hits, mid 90.1, z 0.19; contrast +5.4 pp, z 2.38. Game key = second segment of the ticker. Cluster z = sum of per-game sums of `y - m` divided by the root of the sum of their squares.
- T3: 310 games, 27 test dates from 2026-11-15, 206 out-of-fold games.
- T4: 1,918 of 1,932 rows joined, 853 unique legs. T5: 556 of 562 joined.

## Traps

- `data/raw/nhl_box` holds sealed games; filter on `gameDate` before selecting any field.
- The box JSON has no usable last-period field at `.gameOutcome.lastPeriodType` or `.periodDescriptor.periodType` (both null). Detect shootouts with goalie ice time: `L >= 3900`.
- Without the shootout fix the shootout winner is counted as an empty-net goal (37 false goals).
- `research/nhl/cos050_cos051_2026-12-22/phys/pbp` is empty and the CLA-068, CLA-158 and CLA-343 `g343` extracts are gone, so the player-level share cannot be rebuilt.
- `xenf` of a team equals `xsix` of its opponent, so their tercile cuts and their correlations with the mirrored outcome are identical.
- A date-clustered t on `hit - mid` is inflated when a cell is near 100% hits; use the mid-implied variance `mid * (1 - mid) / n`.

## Program 1: per-game states (`cat data/raw/nhl_box/*.json | jq -c '<program>' > O/tg924.jsonl`)

```
def sec: split(":") | (.[0] | tonumber) * 60 + (.[1] | tonumber); select(.gameDate < "2026-12-27") | select(.gameState == "OFF" or .gameState == "FINAL") | (.periodDescriptor.periodType // .gameOutcome.lastPeriodType // null) as $lp | .homeTeam.score as $hs | .awayTeam.score as $as | ([.playerByGameStats.homeTeam.goalies[] | (.toi | sec)] | add) as $th | ([.playerByGameStats.awayTeam.goalies[] | (.toi | sec)] | add) as $ta | ([.playerByGameStats.homeTeam.goalies[] | .goalsAgainst] | add) as $gah | ([.playerByGameStats.awayTeam.goalies[] | .goalsAgainst] | add) as $gaa | ([3600, $th, $ta] | max) as $L | (if $lp == "SO" and $hs > $as then $hs - 1 else $hs end) as $H | (if $lp == "SO" and $as > $hs then $as - 1 else $as end) as $A | {id: (.id | tostring), d: .gameDate, h: .homeTeam.abbrev, a: .awayTeam.abbrev, H: $H, A: $A, lp: $lp, L: $L, ph: ($L - $th), pa: ($L - $ta), eh: ($H - $gaa), ea: ($A - $gah)}
```

Shootout fix (`jq -c '<program>' O/tg924.jsonl > O/tg924b.jsonl`):

```
(.L >= 3900) as $so | . + {so: $so, eh: (if $so and .H > .A then .eh - 1 else .eh end), ea: (if $so and .A > .H then .ea - 1 else .ea end)}
```

## Program 2: strictly prior features (`jq -s -c '<program>' O/tg924b.jsonl > O/asof924.jsonl`)

```
def addo($a; $b): reduce ($b | to_entries[]) as $e ($a; .[$e.key] = ((.[$e.key] // 0) + $e.value)); sort_by([.d, .id]) | group_by(.d) | . as $D | foreach $D[] as $day ({tm: {}, lg: {n: 0, pull: 0, eng: 0}, out: []}; . as $st | .out = [$day[] | . as $g | ({tm: $g.h, op: $g.a, home: true, y: {enfs: $g.pa, pull: $g.ph, engf: $g.eh, enga: $g.ea, mar: ($g.H - $g.A), tot: ($g.H + $g.A)}}, {tm: $g.a, op: $g.h, home: false, y: {enfs: $g.ph, pull: $g.pa, engf: $g.ea, enga: $g.eh, mar: ($g.A - $g.H), tot: ($g.H + $g.A)}}) | . + {id: $g.id, d: $g.d, so: $g.so, T: ($st.tm[.tm] // null), O: ($st.tm[.op] // null), LG: $st.lg}] | reduce $day[] as $g (.; .tm[$g.h] = addo(.tm[$g.h] // {}; {n: 1, pull: $g.ph, enfs: $g.pa, engf: $g.eh, enga: $g.ea, gf: $g.H, ga: $g.A}) | .tm[$g.a] = addo(.tm[$g.a] // {}; {n: 1, pull: $g.pa, enfs: $g.ph, engf: $g.ea, enga: $g.eh, gf: $g.A, ga: $g.H}) | .lg = addo(.lg; {n: 2, pull: ($g.ph + $g.pa), eng: ($g.eh + $g.ea)})); .out[]) | select(.T != null and .O != null and .LG.n > 0) | (.LG.pull / .LG.n) as $ls | (.LG.eng / .LG.n) as $le | select($ls > 0 and $le > 0) | ((.T.enfs + 10 * $ls) / (.T.n + 10)) as $tenfs | ((.O.pull + 10 * $ls) / (.O.n + 10)) as $opull | ((.T.pull + 10 * $ls) / (.T.n + 10)) as $tpull | ((.O.enfs + 10 * $ls) / (.O.n + 10)) as $oenfs | ((.T.engf + 10 * $le) / (.T.n + 10)) as $tengf | ((.O.enga + 10 * $le) / (.O.n + 10)) as $oenga | {id, d, tm, op, home, so, n: .T.n, on: .O.n, xenf: ($tenfs * $opull / ($ls * $ls)), xsix: ($tpull * $oenfs / ($ls * $ls)), xgf: ($tengf * $oenga / ($le * $le)), sdif: (((.T.gf - .T.ga) / (.T.n + 10)) - ((.O.gf - .O.ga) / (.O.n + 10))), y}
```

## Program 3: shared walk-forward pieces (used by T2 and T3)

```
def lg: (. / (1 - .)) | log; def sg: 1 / (1 + ((0 - .) | exp)); def fit($R; zf): reduce range(0; 8) as $it ([0, 0]; . as $ab | (reduce $R[] as $r ([0, 0, 0, 0, 0]; ($r | zf) as $z | (($r.off + $ab[0] + $ab[1] * $z) | sg) as $p | ($p * (1 - $p)) as $w | [.[0] + ($r.yE - $p), .[1] + ($r.yE - $p) * $z, .[2] + $w, .[3] + $w * $z, .[4] + $w * $z * $z])) as $s | ($s[1] - 0.1 * $ab[1]) as $g1 | ($s[2] * ($s[4] + 0.1) - $s[3] * $s[3]) as $det | [($ab[0] + (($s[4] + 0.1) * $s[0] - $s[3] * $g1) / $det), ($ab[1] + ($s[2] * $g1 - $s[3] * $s[0]) / $det)]);
```

`fit` is a two-parameter offset logistic (intercept `a`, slope `b`, ridge 0.1 on `b`, 8 Newton steps). Each row needs `off`, `yE` and the regressor selected by `zf`.

- **T2** (`cat O/asof924.jsonl R/CLA-916_scripts/nhl916.jsonl | jq -n -c`): index exposure rows by `d + "|" + tm`; per leg build the event probability `mY` (mid for YES, 1 − mid for NO, clipped to 0.01–0.99), `yE`, `off = mY | lg`, `z1 = ln xenf`, `z2 = ln xsix`, `z3 = ln xgf`, `z4 = sdif`; for each date index 4 and up fit five arms on earlier dates and predict that date; tercile cuts `q(1/3)`, `q(2/3)` of `z1`, `z2` from the training legs. Score `pow(p - yE; 2) - pow(mY - yE; 2)` with date clusters.
- **T3** (`cat O/asof924.jsonl R/CLA-622_scripts/g622.jsonl | jq -n -c`): index exposure rows by game id (`nid`); the favourite row is the one whose `y.mar` equals `fm`; base regressor `pfc | lg` for margins and `ou + 5 * (poc - 0.5) - 6` for totals; arm regressor `ln xenf` (margins), `ln((xenf + xsix) / 2)` (totals), `ln xgf` (empty-net goal); test dates are those with 100 or more earlier games.
- **T1** (`jq -s -c` on `O/asof924.jsonl`): Pearson correlations and pooled terciles over rows with `n >= 10 and on >= 10`; blocks split at 2026-11-25 and 2026-12-11.

## Program 4: placed legs (`grep -h KXNHL research/loss_autopsy/legs_all.jsonl | jq -c '<program>' > O/placed924.jsonl`)

```
def tc: if . == "LA" then "LAK" elif . == "NJ" then "NJD" elif . == "SJ" then "SJS" elif . == "TB" then "TBL" else . end; ["ANA","BOS","BUF","CAR","CBJ","CGY","CHI","COL","DAL","DET","EDM","FLA","LA","MIN","MTL","NJ","NSH","NYI","NYR","OTT","PHI","PIT","SEA","SJ","STL","TB","TOR","UTA","VAN","VGK","WPG","WSH"] as $K | select((.ticker | test("26DEC2[789]|26DEC3[01]|27JAN")) | not) | . as $r | ($r.ticker | split("-")) as $s | ($s[1][7:]) as $gs | ([2, 3] | map(. as $i | select(any($K[]; . == $gs[0:$i]) and any($K[]; . == $gs[$i:])) | [$gs[0:$i], $gs[$i:]]) | first) as $ah | select($ah != null) | ($s[1][2:5]) as $mon | (if $mon == "OCT" then "10" elif $mon == "NOV" then "11" else "12" end) as $mm | ($s[2] // "") as $x | (if ($x | startswith($ah[0])) and ($x | startswith($ah[1])) then (if ($ah[0] | length) > ($ah[1] | length) then $ah[0] else $ah[1] end) elif ($x | startswith($ah[0])) then $ah[0] elif ($x | startswith($ah[1])) then $ah[1] else null end) as $tm | {t: $r.ticker, mk: $r.market, side: $r.side, d: ("2026-" + $mm + "-" + $s[1][5:7]), aw: ($ah[0] | tc), hm: ($ah[1] | tc), tm: (if $tm == null then null else ($tm | tc) end), k: ($s | last | [scan("[0-9]+")] | last | if . == null then null else tonumber end), ask: $r.ask, y: (if $r.result == "hit" then 1 elif $r.result == "miss" then 0 else null end), combo: $r.combo, tag: $r.tag}
```

- **T4** (`cat O/asof924.jsonl O/placed924.jsonl | jq -n -c`): cuts from exposure rows with `d < "2026-12-01"` and 10+ prior games; totals join on the home team row and use `(xenf + xsix) / 2`; unique legs are the first row per `t + side`; standard error clustered on `d + aw + hm`.
- **T5** (`cat O/asof924.jsonl R/CLA-918_scripts/d918.jsonl | jq -n -c`): same cuts; team codes mapped with `tc` plus `UTAH` to `UTA`; join on `d + "|" + team`.
