# CLA-209 helper files

Everything in the CLA-209 report was computed with single-line inline `jq` (Python and DuckDB are refused in this runner). No database or parquet file was read. `S` = `research/claude_architect/reports/CLA-209_scripts`, `S182` and `S185` the matching folders of CLA-182 and CLA-185.

## Files

| File | Rows | Built from | Fields |
|---|---:|---|---|
| `pl.jsonl` | 4,711 | `S182/placed_status.jsonl` (NFL removed) + `S185/placed.jsonl` rows with `d >= 2026-12-24` | `src` (`dev` = Dec 1–23, `fw` = Dec 25–26), `d`, `sport`, `tk`, `sd`, `y`, `ask`, `pt` placement epoch, `prot`; dev rows keep `ps`, `lsr`, `hz0`, `qage0`, `mage0`, `tmid0`, `calp`; fw rows keep `tag`, `tip0`. Unique per ticker, side, date at the earliest placement |
| `pj.jsonl` | 4,711 | `pl.jsonl` + `research/forward_tracker/runs.jsonl` + `S182/q.jsonl` | `pl` row plus `q` = `{cur, prev, first, n, cl, tip}` (latest, previous and first tracker row at or before placement, count, last row before tip, tip epoch) and `lr` = latest logger run at or before placement covering the sport. `q` is null when the leg is not in the tracker; `q.cur` is null when it entered the tracker only after placement |
| `pf.jsonl` | 2,889 | `pj.jsonl`, rows with `q.cur` | `c` class (`floor` YES prop, `ceil` NO prop, `spr`, `tot`, `ml`), `mid`, `w`, `cp`, `ca` change age (min), `la` look age (min), `seen` (a run more than 5 min after the last change), `mage` (h), `nq`, `kind` (`first`, `model_only`, `px_up`, `px_dn`, `px_flat`), `dmid`, `dcp`, `ttip` minutes to tip (negative = after tip), `clmid` last pre-game mid, `fmid` |
| `asof.jsonl` | 31,060 | `S185/panel.jsonl` + `S185/panel26.jsonl` (outcomes) + `S182/q.jsonl` | Per graded leg: `c1`/`p1` = row in force at tip − 60 min and the one before it, `c3`/`p3` the same at tip − 180 min, `tip`, `y`, `d`, `s`, `m`, `sd` |
| `shadow_dec25_26.jsonl` | 493 | `pj.jsonl`, `src == "fw"` | Schema `cla209.source_status.v2` (report section 10.3) |
| `cla209_source_status_v2.py` | — | — | Prototype of the sidecar. **Not executed.** Run `--selftest` first |

## Build programs

**`pl.jsonl`** (`cat S182/placed_status.jsonl S185/placed.jsonl | jq -c -n`):

```
[inputs | if has("pt") then select(.sport != "nfl") | {src:"dev", d, sport: (if .sport=="cbb" then "ncaab" else .sport end), tk, sd, y, ask, pt, prot, ps, lsr, hz0: .hz_m, qage0: .qage_m, mage0: .mage_h, tmid0: .tmid, calp} else select(.d >= "2026-12-24" and .pts != null and .a != null and .y != null and (.sp == "nba" or .sp == "nhl" or .sp == "cbb" or .sp == "ncaab")) | {src:"fw", d, sport: (if .sp=="cbb" then "ncaab" else .sp end), tk: .m, sd: .s, y, ask: .a, pt: .pts, prot: (.m|test("PROT")), tag, tip0: .tip} end] | group_by([.tk, .sd, .d]) | map(min_by(.pt)) | .[]
```

**`pj.jsonl`** (`cat S/pl.jsonl research/forward_tracker/runs.jsonl S182/q.jsonl | jq -c -n`; relies on `q.jsonl` being in time order, which was checked: 0 out-of-order rows):

```
reduce inputs as $r ({P:{}, R:{}, S:{}, runs:[]}; if ($r|has("pt")) then (($r.tk|gsub("PROT";""))+":"+$r.sd) as $k | ($r.tk+":"+$r.sd+"|"+$r.d) as $id | .P[$k] += [{id:$id, pt:$r.pt}] | .R[$id] = $r elif ($r|has("run_at")) then .runs += [{t: (($r.run_at[0:19]+"Z"|fromdateiso8601)+28800), sp: ($r.by_sport|keys)}] else (.P[$r.l]) as $pl | if $pl == null then . else reduce $pl[] as $p (.; (if $r.t <= $p.pt then .S[$p.id] = {prev: (.S[$p.id].cur // null), cur: {t:$r.t, mg:$r.mg, a:$r.a, b:$r.b, cp:$r.cp}, n: ((.S[$p.id].n // 0)+1), first: (.S[$p.id].first // {t:$r.t,a:$r.a,b:$r.b,cp:$r.cp}), cl: (.S[$p.id].cl // null), tip: $r.tip} else . end) | (if $r.t < $r.tip then .S[$p.id].cl = {t:$r.t,a:$r.a,b:$r.b} | .S[$p.id].tip = $r.tip else . end)) end end) | . as $st | $st.R | to_entries[] | .value as $row | ($st.S[.key]) as $s | $row + {q: $s, lr: ([$st.runs[] | select(.t <= $row.pt and (.sp|index($row.sport))) | .t] | max)}
```

**`pf.jsonl`** (`jq -c` on `pj.jsonl`):

```
select(.q != null and .q.cur != null) | .q as $q | def md($x): if $x == null then null elif ($x.b != null and $x.b > 0) then (($x.a + $x.b)/2) else $x.a end; md($q.cur) as $mid | md($q.prev) as $pm | (.tk | split("-") | length) as $seg | {src, d, sport, tk, sd, y, ask, prot, ps, lsr, tag, pt, c: (if $seg >= 4 then (if .sd == "yes" then "floor" else "ceil" end) elif (.tk|test("TOTAL")) then "tot" elif (.tk|test("SPREAD")) then "spr" else "ml" end), mid: $mid, w: (if $q.cur.b != null then ($q.cur.a - $q.cur.b) else null end), cp: $q.cur.cp, ca: ((.pt - $q.cur.t)/60), la: (if .lr != null then ((.pt - .lr)/60) else null end), seen: (if .lr != null then ((.lr - $q.cur.t) > 300) else null end), mage: (if $q.cur.mg != null then ((.pt - $q.cur.mg)/3600) else null end), nq: $q.n, kind: (if $q.prev == null then "first" elif ($q.prev.a == $q.cur.a and $q.prev.b == $q.cur.b) then "model_only" elif ($mid > $pm) then "px_up" elif ($mid < $pm) then "px_dn" else "px_flat" end), dmid: (if $pm != null then ($mid - $pm) else null end), dcp: (if ($q.prev != null and $q.prev.cp != null and $q.cur.cp != null) then ($q.cur.cp - $q.prev.cp) else null end), ttip: (($q.tip - .pt)/60), clmid: md($q.cl), fmid: md($q.first)}
```

**`asof.jsonl`** (`cat S185/panel.jsonl S185/panel26.jsonl S182/q.jsonl | jq -c -n`):

```
reduce inputs as $r ({Y:{}, S:{}}; if ($r|has("nq")) then (if $r.y != null then .Y[$r.l] = {y: $r.y, d: $r.d, s: $r.s, m: $r.m, sd: $r.sd} else . end) else (if .Y[$r.l] == null then . else (if $r.t <= ($r.tip - 3600) then .S[$r.l] = {p1: (.S[$r.l].c1 // null), c1: {t:$r.t,a:$r.a,b:$r.b,cp:$r.cp,mg:$r.mg}, p3: (.S[$r.l].p3 // null), c3: (.S[$r.l].c3 // null), tip: $r.tip} else . end) | (if $r.t <= ($r.tip - 10800) then .S[$r.l].p3 = (.S[$r.l].c3 // null) | .S[$r.l].c3 = {t:$r.t,a:$r.a,b:$r.b,cp:$r.cp,mg:$r.mg} else . end) end) end) | . as $st | $st.S | to_entries[] | ($st.Y[.key]) as $y | {l: .key} + $y + .value
```

**`shadow_dec25_26.jsonl`** (`jq -c` on `pj.jsonl`): the flag block is

```
[ (if $mtt != null and $mtt < -15 and ($live|not) then "PHASE_LIVE_NO_LIVE_P" else empty end), (if $mtt != null and $mtt < 0 and $mtt >= -15 then "PHASE_TIPPING" else empty end), (if $c == null then "NO_TRACKER_QUOTE" else empty end), (if $la == null or $la > 90 then "LOOK_STALE_90M" else empty end), (if $ca != null and $ca <= 35 and ($kind == "px_dn" or $kind == "first") then "QUOTE_SETTLING" else empty end), (if $c != null and $c.b != null and ($c.a - $c.b) >= 0.045 then "QUOTE_WIDE_5C" else empty end), (if $c != null and $c.mg != null and ((.pt - $c.mg)/3600) >= 6 then "MODEL_STALE_6H" else empty end), (if $c != null and $c.cp == null then "NO_MODEL_P" else empty end) ]
```

with `$c = .q.cur`, `$mtt = (.q.tip - .pt)/60`, `$ca = (.pt - $c.t)/60`, `$la = (.pt - .lr)/60`, `$kind` as in `pf.jsonl` and `$live = (.tag | test("LIVE"))`.

## Shared functions

```
def cl(f): (group_by(.d) | map({n: length, s: (map(f) | add)})) as $g | ($g | map(.n) | add) as $N | (($g | map(.s) | add) / $N) as $e | ($g | length) as $D | {e: ($e*10000|round/100), se: (if $D > 1 then (((($g | map((.s - $e * .n) | . * .) | add) * $D / ($D - 1)) | sqrt) / $N *10000|round/100) else null end), D: $D};
def wd(fl1; fl0; r): (group_by(.d) | map({a: map(select(fl1) | r), b: map(select(fl0) | r)}) | map(select((.a|length) >= 5 and (.b|length) >= 5)) | map({w: ((.a|length) * (.b|length) / ((.a|length) + (.b|length))), dd: ((.a|add/length) - (.b|add/length))})) as $g | ($g | map(.w) | add) as $W | (($g | map(.w * .dd) | add) / $W) as $e | ($g|length) as $D | {e: ($e*10000|round/100), se: ((($g | map((.w * (.dd - $e)) | . * .) | add) * $D / ($D - 1) | sqrt) / $W * 10000|round/100), D: $D, pos: ($g | map(select(.dd > 0)) | length)};
```

- `cl` = mean and date-clustered standard error, in percentage points. `wd` = within-date contrast between two groups (dates with five or more legs in each), weighted by `n1·n0/(n1+n0)`.
- Walk-forward shift: the `wf` function of `S185/README.md`, rows carrying `p0` and a list of cell keys `ks`; the first five dates train only.

## Row sets by report section

| Section | Rows |
|---|---|
| 3.2 | `S185/featx.jsonl` by sport: `hz > 1.5` (last change 90+ min before tip) and `look >= 1.5` (true gap). Placed legs: quantiles of `la` in `pf.jsonl`, `src == "dev"`, `ttip >= 0` |
| 3.3 | `S185/featx.jsonl`, `mid >= 0.9`, `w <= 0.0501`; cells `look >= 1.5`, else `hz > 1.5`, else changed |
| 4.1–4.5 | `pf.jsonl`, `ttip >= 0`; bands `ca <= 35`, `<= 90`, above; folds `d <= 2026-12-08`, `<= 2026-12-17`, later; forward = `src == "fw"`; walk-forward over dev and fw dates together (test dates Dec 11–26) |
| 4.6 band table | `S185/panel.jsonl`, `c1` row, `mid >= 0.9`, `w <= 0.0501`, change age `(tip − 3600 − c1.t)/60` |
| 4.6 kind and sport tables | `asof.jsonl`, `c1`/`p1`, `mid >= 0.75`, `w <= 0.0501`; closing mid from `S185/panel.jsonl` `L` |
| 5 | `S185/featx.jsonl`, `s == "nba"`, `mid >= 0.9`; train = rows without `g26`, test = `g26`; shift = `sum(y − mid)/(n + 200)` per flag cell |
| 6.1 | `pj.jsonl` rows with `pt > q.tip` (earliest-placement rule); `S185/placed.jsonl`, `d >= 2026-12-25`, `hz < −0.25`, tag without `LIVE`, unique by `[m, s]` (filter-first rule) |
| 6.2 | `S185/placed.jsonl` grouped by `tk`; ticket holds an unlabelled leg with `hz < 0` or `hz < −0.25` |
| 6.3 | `cat research/preflight/receipts/2026-12-26/*.json`; objects whose string values include `zero_closed_settled_started` |
| 7 | `grep n_voided_legs data/real_kalshi_combos.jsonl`; `.result` counts in `research/loss_autopsy/legs_all.jsonl` |

## Check values

- `pj.jsonl`: 4,711 rows; 2,889 with `q.cur` (2,528 dev, 361 fw); 2,577 with `q.prev`; max difference between `ca` and CLA-182's rounded `qage_m` is 0.5 min.
- 4.1: 695 / 821 / 838 legs, hit − ask −3.00 / −0.89 / +1.30 pp (CLA-182: 724 / 792 / 838 on whole-minute ages).
- 6.1: 109 dev legs 15+ min after tip with no live label, hit 0.8440, ask 0.8961 (CLA-182's figure).
- 6.2: 50 tickets, $160.51, 11 lost only on those legs ($40.77) (CLA-185's figure).
- 4.6: 22,443 as-of legs; walk-forward 7,044 test legs, Brier of the mid 0.05445.

## Traps

- The tracker's last row for a leg is its last **change** (`ft_common.py:61-63`). Its age is not staleness; use `runs.jsonl` for the last look, which is known per sport only.
- Model age read from the last changed row is tied to change age: 210 of 217 placed legs with a model stamp under an hour old also changed in the last 35 minutes.
- `S185/panel.jsonl` rows carry `c1` as well as `nq`; when streaming it together with `asof.jsonl`, branch on `has("nq")`, not on `has("c1")`.
- Unique-leg-then-filter and filter-then-unique give 25 and 85 in-play legs for Dec 25–26. Say which rule a count uses.
- A recursive search for the check name also matches the name string itself; filter detail strings on "already started".
- `ceil` in `pf.jsonl` holds NBA and NHL NO props together; `floor` holds YES props of both sports.
