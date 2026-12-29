# CLA-185 scripts and extracts

Written 2026-12-27. Everything here was produced with inline `jq` (Python and DuckDB were refused in this runner). Each program is one line; paste it as the single-quoted `jq` argument. Paths are relative to the repo root; `S` stands for `research/claude_architect/reports/CLA-185_scripts`.

## Files

| File | Rows | Content |
|---|---:|---|
| `panel.jsonl` | 32,773 | One row per tracked leg with a pre-tip quote: `l` leg, `tk`, `s` sport, `m` market, `sd` side, `th`, `g` game id, `tip` (epoch), `nq` pre-tip rows, `L` last pre-tip row `{t, a, b, cp, mp, mg, inj, cn}`, `F` first row, `c12/c6/c3/c1` latest row at or before tip minus 12/6/3/1 h, `amin/amax`, `y` (1 hit, 0 miss, null ungraded), `lr` last logger run before tip covering the sport (epoch), `d` PT slate date |
| `panel26.jsonl` | 1,265 | Dec 26 rows of `panel.jsonl` with `y` from `CLA-173_scripts/dec26.jsonl` |
| `featx.jsonl` | 32,368 | Flat rows for graded legs, Dec 3–26: `c` class (`floor`, `ceil`, `tot`, `spr`, `ml`), `a, b, mid, w`, `cp, mp`, `hz` quote age at tip (h), `look` tip minus last logger run (h), `quiet` last run minus last change (h), `age` forecast age at last change (h), `aget` forecast generation to tip (h), `inj`, `cn`, `nq`, `post` (tip after 2026-12-24 11:02 PT), `fa, fmid, fhz` first quote, `m12/a12 ... m1/a1` checkpoint mids and asks, `g26` true on Dec 26 rows |
| `placed.jsonl` | 18,117 | `CLA-175_scripts/tl.jsonl` rows plus `tip` (tracker tip of the leg's game, epoch), `pts` (placement epoch), `hz` hours to tip at placement (negative = after scheduled tip; null when the game is not in the tracker) |
| `cla185_source_timing_shadow.py` | — | Prototype for report section 10.2. **Not executed.** |

Deleted after use to save disk (rebuild with the programs below): `snap.jsonl` (220,855 rows, 70 MB), `legs0.jsonl`, `feat.jsonl`. `CLA-182_scripts/q.jsonl` is an equivalent slim copy of the tracker log.

## Build programs

**1. `snap.jsonl`** from `research/forward_tracker/log.jsonl` (`jq -c`):

```
def ep: capture("^(?<d>.{19})(\\.[0-9]+)?(?<z>Z|[+-][0-9]{2}:[0-9]{2})") as $c | ($c.d + "Z" | fromdateiso8601) as $u | if $c.z == "Z" then $u else (($c.z[1:3]|tonumber) * 3600 + ($c.z[4:6]|tonumber) * 60) as $o | if $c.z[0:1] == "-" then $u + $o else $u - $o end end; {l:.leg, tk:.ticker, s:.sport, m:.market, sd:.side, th:.threshold, pl:.player, g:.game_id, tip:(.tip|ep), t:(.logged_at|ep), mg:(try (.model_generated|ep) catch null), a:.ask, b:.bid, cp:.cal_p, mp:.model_p, inj:(.injury // null), cn:.cal_n, mv:.model_version}
```

Check: 220,855 rows; first row tip 1796355000 = 2026-12-04T03:30:00Z = 7:30 PM PT Dec 3.

**2. `legs0.jsonl`** from `snap.jsonl` (`jq -s -c`):

```
group_by(.l) | .[] | (map(select(.t < .tip)) | sort_by(.t)) as $p | select(($p|length) > 0) | $p[0] as $f | $p[-1] as $z | def st($h): ($p | map(select(.t <= ($z.tip - $h * 3600))) | if length > 0 then (.[-1] | {t, a, b, cp, mg}) else null end); {l: $z.l, tk: $z.tk, s: $z.s, m: $z.m, sd: $z.sd, th: $z.th, g: $z.g, tip: $z.tip, nq: ($p|length), npost: (length - ($p|length)), L: ($z | {t, a, b, cp, mp, mg, inj, cn}), F: ($f | {t, a, b, cp, mg}), c12: st(12), c6: st(6), c3: st(3), c1: st(1), amin: ($p | map(.a) | min), amax: ($p | map(.a) | max)}
```

**3. `panel.jsonl`**: `cat research/forward_tracker/results.jsonl research/forward_tracker/runs.jsonl S/legs0.jsonl | jq -c -n '...'`:

```
foreach inputs as $r ({res:{}, runs:[]}; if ($r|has("result")) then (if ($r.result == "yes" or $r.result == "no") then .res[$r.ticker] = $r.result else . end) elif ($r|has("run_at")) then .runs += [{t: (($r.run_at[0:19] + "Z" | fromdateiso8601) + 28800), sp: ($r.by_sport|keys)}] else . end; if ($r|has("nq")) then (.res[$r.tk]) as $rr | (.runs | map(select(.t < $r.tip and (.sp | index($r.s)))) | map(.t) | max) as $lr | $r + {y: (if $rr == null then null elif $rr == $r.sd then 1 else 0 end), lr: $lr, d: ($r.tip - 28800 | strftime("%Y-%m-%d"))} else empty end)
```

Check: 32,773 rows; 31,103 with `y` and a bid. The `+ 28800` assumes Pacific Standard Time, which holds for every December stamp.

**4. `panel26.jsonl`**: `cat research/claude_architect/reports/CLA-173_scripts/dec26.jsonl S/panel.jsonl | jq -c -n '...'`:

```
foreach inputs as $r ({y:{}}; if ($r|has("lt")) then .y[$r.t + ":" + $r.sd] = $r.y else . end; if ($r|has("nq")) and $r.y == null and $r.d == "2026-12-26" then (.y[$r.l]) as $yy | select($yy != null) | $r + {y: $yy} else empty end)
```

**5. feature rows** (`jq -c`; run on `panel.jsonl`, then on `panel26.jsonl` with `g26: true` added, and concatenate into `featx.jsonl`):

```
("2026-12-24T19:02:00Z"|fromdateiso8601) as $cut | select(.y != null and .L.b != null) | def cls: if (.m|startswith("player")) then (if .sd == "yes" then "floor" else "ceil" end) elif .m == "total" then "tot" elif .m == "spread" then "spr" else "ml" end; def md($q): if $q == null or $q.b == null then null else (($q.a + $q.b) / 2) end; {l, s, m, sd, th, c: cls, g, d, tip, y, a: .L.a, b: .L.b, mid: md(.L), w: (.L.a - .L.b), cp: .L.cp, mp: .L.mp, hz: ((.tip - .L.t) / 3600), look: (if .lr then ((.tip - .lr) / 3600) else null end), quiet: (if .lr then ((.lr - .L.t) / 3600) else null end), age: (if .L.mg then ((.L.t - .L.mg) / 3600) else null end), aget: (if .L.mg then ((.tip - .L.mg) / 3600) else null end), inj: .L.inj, cn: .L.cn, nq, post: (.tip > $cut), fa: .F.a, fmid: md(.F), fhz: ((.tip - .F.t) / 3600), m12: md(.c12), a12: (.c12.a // null), m6: md(.c6), a6: (.c6.a // null), m3: md(.c3), a3: (.c3.a // null), m1: md(.c1), a1: (.c1.a // null), amin, amax}
```

**6. `placed.jsonl`**: `cat S/panel.jsonl research/claude_architect/reports/CLA-175_scripts/tl.jsonl | jq -c -n '...'` with `def ep` from program 1 in front:

```
foreach inputs as $r ({tip: {}}; if ($r|has("nq")) then .tip[($r.tk | split("-") | .[1])] = $r.tip else . end; if ($r|has("tag")) then (.tip[$r.g]) as $t | (try ($r.ts | ep) catch null) as $p | $r + {tip: $t, pts: $p, hz: (if $t != null and $p != null then (($t - $p) / 3600) else null end)} else empty end)
```

Check: 18,117 rows, 9,462 with `hz`, 252 tickets with at least one tip.

## Shared analysis functions

```
def r4: if . == null then null else (. * 10000 | round) / 10000 end;
def sq: . * .;
def cl($rows; f): ($rows | group_by(.d) | map({n: length, s: (map(f) | add)})) as $g | ($g | map(.n) | add) as $N | (($g | map(.s) | add) / $N) as $e | ($g | length) as $D | {e: $e, se: (if $D > 1 then ((($g | map((.s - $e * .n) | . * .) | add) * $D / ($D - 1)) | sqrt) / $N else null end)};
def bk($v; $e): if $v == null then "na" else ([$e[] | select($v >= .)] | length | tostring) end;
def clp: if . > 0.995 then 0.995 elif . < 0.5 then 0.5 else . end;
def wf: group_by(.d) | sort_by(.[0].d) | reduce .[] as $G ({cells: {}, out: [], i: 0}; . as $st | .out += (if $st.i >= 5 then [$G[] | . as $r | {d: $r.d, y: $r.y, post: $r.post, c: $r.c, alt: $r.alt, p: ([$r.p0] + ($r.ks | map(($st.cells[.] // {s: 0, n: 0}) as $c | (($r.p0 + $c.s / ($c.n + 200)) | clp))))}] else [] end) | .cells = (reduce $G[] as $r (.cells; reduce $r.ks[] as $k (.; .[$k] = ((.[$k] // {s: 0, n: 0}) | .s += ($r.y - $r.p0) | .n += 1)))) | .i += 1) | .out;
def dif($x; fl; r): ($x | map(select(fl))) as $a | ($x | map(select(fl | not))) as $b | (($a | map(r) | add) / ($a | length)) as $m1 | (($b | map(r) | add) / ($b | length)) as $m0 | ($a | length) as $n1 | ($b | length) as $n0 | ($x | group_by(.d) | map(map(if fl then ((r) - $m1) / $n1 else (0 - ((r) - $m0)) / $n0 end) | add)) as $T | ($T | length) as $D | {diff: ($m1 - $m0), se: ((($T | map(. * .) | add) * $D / ($D - 1)) | sqrt)};
```

- `cl` gives a mean and a date-clustered standard error. `dif` gives a flagged-minus-unflagged contrast with a date-clustered standard error.
- `wf` is the walk-forward shift: each row carries a baseline `p0`, a comparator `alt` and a list of cell keys `ks`; each key's shift is `sum(y − p0) / (n + 200)` over earlier dates; the first five dates are training only. Output `p[0]` is the baseline and `p[j]` the j-th key's shifted probability. Score with `cl($x; ((.y - .p[j]) | sq) - ((.y - .p[0]) | sq))`.
- Bucket edges: `look [0.5,1,3]`, `hz [0.5,1,2,4,8]`, `quiet [0.1,1,3]`, `age [0.5,2,8,20]`, `aget [1.5,4,12,24]`, `nq [2,4,7]`.

## Row sets used by each report section

| Section | Rows (`jq -s` on the named file) |
|---|---|
| 4.1 | `panel.jsonl`, `y != null`; for each of `F, c12, c6, c3, c1, L`: quote ask ≥ 0.9 and `a − b ≤ 0.05` |
| 4.2 | `featx.jsonl`; one row per leg and checkpoint in `12, 06, 03, 01, L` with ask ≥ 0.9 and `2·(a − mid) ≤ 0.0501`; `p0` = mid, `alt` = ask, `ks = ["P", "C|class", "H|checkpoint", "HC|checkpoint|class"]` |
| 5.1 | `featx.jsonl` rows without `g26`, `a ≥ 0.9 and w ≤ 0.05` |
| 5.2 | `featx.jsonl`, `a ≥ 0.9 and w ≤ 0.0501`; `p0` = mid, `alt` = ask; ten keys (pooled, class, and the six bucketed features, plus sport × age and class × aget) |
| 5.3 | `featx.jsonl`, `cp ≥ 0.9 and w ≤ 0.0501`; `p0` = cp, `alt` = mid |
| 5.4 | `featx.jsonl`, `w ≤ 0.0501`; flag `(look ≥ 1) or (age ≥ 8)`; `dif` on `.y − .mid` or `.y − .cp` |
| 5.5 | `featx.jsonl`, `a ≥ 0.9 and w ≤ 0.0501`; halves `d ≤ 2026-12-12` and `d ≥ 2026-12-13`; cells with 40+ legs in each half |
| 6 | `featx.jsonl`, `fa ≥ 0.9`, first-quote width ≤ 5c, `nq ≥ 2`, `fhz − hz ≥ 1` |
| 7 | `placed.jsonl`, `hz != null and a ≥ 0.9 and a < 0.995`; unique leg = first row per `[m, s]` inside each group; live label = tag matches `LIVE` |

## Check values

- 4.1 last quote, all classes: 10,727 legs, hit 0.9333, mid 0.9318, Brier mid 0.0614.
- 4.2 pooled test: 31,988 rows, 17 dates, Brier mid 0.06197; checkpoint shift −0.00000 (SE 0.00001).
- 5.2 pooled test: 8,806 legs, Brier mid 0.05988.
- 5.3 pooled test: 7,718 legs, Brier cp 0.06866; mid minus cp −0.00330 (SE 0.00072).
- 5.5: 111 cells, correlation −0.0753, 54 same sign.
- 6: 4,501 legs; Brier first 0.06823, last 0.06812.
- 7: after tip with no live label 211 legs, hit 0.8768, ask 0.9383; pre-game 1,771 legs, hit 0.9181, ask 0.9272; contrast −0.0524 (SE 0.0229).

## Traps

- Pass 4.1 and 5.1 used a strict `w <= 0.05`; later passes used `<= 0.0501`. The strict form drops 299 legs whose width is exactly 5c (floating point), so last-look counts are 10,727 (through Dec 25) and 11,428 (through Dec 26).
- The tracker's last row for a leg is its last *change*. Use `runs.jsonl` for the last look.
- `results.jsonl` ends early on Dec 26, so Dec 26 legs are ungraded there.
- A date-clustered standard error on two dates (the forward holdout) is not usable; report the point value only.
- Ticket tags are the only live marker in `tl.jsonl`; several untagged ticket families may have been meant as live.
