# CLA-212 scripts and extracts

Produced on 2026-12-27 with read-only, single-line inline `jq` (the runner refuses `python3`, `duckdb` and `jq -f`). No database, RFQ, order or network endpoint was touched. Paths are relative to the repo root. `R` below stands for `research/claude_architect/reports`.

## Files

| File | Rows | Content |
|---|---|---|
| `legs_depth.jsonl` | 5,356 | One row per placed leg (market + side) at ask 0.85–0.995 from `R/CLA-175_scripts/tl.jsonl`, women's college legs removed. Fields: `m`, `s`, `sp`, `cls`, `ser`, `g` (game key), `d` (game date), `a` (ask at placement), `y`, `kmin` / `kmax` (fewest / most legs from the leg's game on any ticket holding it), `ntix` (tickets holding it), `solo_any`, `shallow` (`kmin <= 3`) |

Inputs reused, not copied: `R/CLA-175_scripts/tl.jsonl` (ticket-leg table through Dec 26), `R/CLA-177_scripts/tl.jsonl` (through Dec 25, with stored model probability `p`, `kg`, `rg`, outcome `o`), `R/CLA-197_scripts/nhl_legs.jsonl` (all quoted NHL points legs Dec 3–21), `R/CLA-111_scripts/wf_legs.jsonl` and `R/CLA-112_scripts/slip_legs.jsonl` (Dabble).

## Shared functions

Date-clustered hit minus ask (rows need `d`, `y`, `a`):

```
def cse: (group_by(.d) | map({s: (map(.y - .a)|add), n: length})) as $C | ($C|map(.n)|add) as $N | (($C|map(.s)|add)/$N) as $e | ($C|length) as $D | {n: $N, dates: $D, ask: ((map(.a)|add)/$N*1000|round/10), hit: ((map(.y)|add)/$N*1000|round/10), diff_pp: ($e*1000|round/10), se_pp: (if $D > 1 then (((($C|map((.s - $e*.n)*(.s - $e*.n))|add) * $D/($D - 1))|sqrt)/$N*1000|round/10) else null end)};
```

Gap between two groups with a date-clustered error and a within-date estimate (rows need `d`, `y`, `a`, `sh` = 1 or 0). For Dabble replace `(.y - .a)` by a field `r`:

```
def dif: (group_by(.d) | map({s1: (map(select(.sh == 1)|(.y - .a))|add // 0), n1: (map(select(.sh == 1))|length), s2: (map(select(.sh == 0)|(.y - .a))|add // 0), n2: (map(select(.sh == 0))|length)})) as $C | ($C|map(.n1)|add) as $N1 | ($C|map(.n2)|add) as $N2 | (($C|map(.s1)|add)/$N1) as $e1 | (($C|map(.s2)|add)/$N2) as $e2 | ($C|length) as $D | ($C|map(select(.n1 > 0 and .n2 > 0))) as $W | ($W|map(.n1*.n2/(.n1 + .n2))|add) as $SW | {n_shallow: $N1, n_deep: $N2, dates: $D, shallow_pp: ($e1*1000|round/10), deep_pp: ($e2*1000|round/10), gap_pp: (($e1 - $e2)*1000|round/10), se_pp: ((($C|map(((.s1 - $e1*.n1)/$N1 - (.s2 - $e2*.n2)/$N2) | . * .)|add) * $D/($D - 1))|sqrt*1000|round/10), within_dates: ($W|length), within_gap_pp: (if $SW == null then null else (($W|map((.n1*.n2/(.n1 + .n2)) * (.s1/.n1 - .s2/.n2))|add)/$SW*1000|round/10) end), within_pos_dates: ($W|map(select((.s1/.n1) > (.s2/.n2)))|length)};
```

Guard every group with `select((map(.sh)|add) > 0 and (map(.sh)|add) < length)` before calling `dif`, or it divides by zero.

## Build

```
jq -s -c '[.[] | select(.sp != "cwbb" and .a != null and .a >= 0.85 and .a < 0.995)] | group_by([.m, .s]) | map({m: .[0].m, s: .[0].s, sp: .[0].sp, cls: .[0].cls, ser: .[0].ser, g: .[0].g, d: .[0].d, a: .[0].a, y: .[0].y, kmin: (map(.k)|min), kmax: (map(.k)|max), ntix: length, solo_any: (any(.[]; .k == 1))} | . + {shallow: (.kmin <= 3)}) | .[]' R/CLA-175_scripts/tl.jsonl > R/CLA-212_scripts/legs_depth.jsonl
```

## Programs (report section in brackets)

**Position in the game [3.2].** On `CLA-175_scripts/tl.jsonl`: rank legs inside each ticket-game by ask, then one row per `[m, s, stage]`.

```
[.[] | select(.sp != "cwbb" and .a != null)] | group_by(.tk) | map(group_by(.g) | map(sort_by(0 - .a) | to_entries | map(.value + {rg: (.key + 1)})) | add) | add | map(select(.a >= 0.85 and .a < 0.995) | . + {stage: (if .k == 1 then "solo" elif .rg == 1 then "first" else "added" end), nc: (if .sp == "cbb" then "NCAAB" else "five" end)}) | group_by([.m, .s, .stage]) | map(.[0]) | group_by([.nc, .stage]) | map({key: (.[0].nc + "|" + .[0].stage)} + cse)
```

**Depth gradient [3.3].** Standard filter, add `kb` (`k1`, `k2-3`, `k4-6`, `k7+` from `.k`), `group_by([.m, .s, .kb]) | map(.[0])`, then `group_by([.sp, .kb]) | map(cse)`. The shallow-against-deep table runs `dif` on `legs_depth.jsonl` with `sh = (if .shallow then 1 else 0 end)`.

**Model rank [3.4].** On `CLA-177_scripts/tl.jsonl` (five sports, graded rows with an ask):

```
group_by(.tk) | map(group_by(.g) | map(length as $kk | (map(select(.p != null))|length) as $pn | sort_by(0 - (.p // 0)) | to_entries | map(.value + {rp: (.key + 1), pn: $pn, kk: $kk}) | sort_by(0 - ((.p // 0) - .a)) | to_entries | map(.value + {re: (.key + 1)})) | add) | add | map(select(.a >= 0.85 and .a < 0.995 and .p != null and .pn == .kk))
```

then stage by `rp` (probability rank) or `re` (edge rank), one row per `[m, s, stage]`, `cse`.

**Unplaced pool [3.5].** `cat R/CLA-175_scripts/tl.jsonl R/CLA-197_scripts/nhl_legs.jsonl | jq -c -n` with

```
reduce inputs as $r ({K: {}, P: []}; if ($r|has("tk")) then (if $r.ser == "KXNHLPTS" then (($r.m + "|" + $r.s) as $key | .K[$key] = ([(.K[$key] // 99), $r.k] | min)) else . end) else .P += [$r] end) | . as $S | [$S.P[] | . + {kmin: $S.K[(.k + "|" + .sd)]}] | map(select(.sd == "no" and .ask >= 0.85 and .ask < 0.995) | . + {a: .ask, grp: (if .kmin == null then "unplaced" elif .kmin <= 3 then "placed_shallow" else "placed_deep" end)})
```

**Walk-forward depth offsets [3.6].** On `CLA-175_scripts/tl.jsonl`, one row per `[m, s]` with `sh`; cells keyed `sp|cls`, `sp|sh`, `sp|cls|sh`, `sh|…`; offset `s / (n + 200)`; test rows dated Dec 1 or later; forecasts clipped to 0.5–0.995:

```
[.[] | select(.sp != "cwbb" and .a != null and .a >= 0.85 and .a < 0.995)] | group_by([.m, .s]) | map(.[0] + {kmin: (map(.k)|min)}) | map(. + {sh: (if .kmin <= 3 then "sh" else "dp" end)}) | group_by(.d) | sort_by(.[0].d) | reduce .[] as $G ({cells: {}, acc: {}}; . as $st | def cl: if . > 0.995 then 0.995 elif . < 0.5 then 0.5 else . end; def off($k): ($st.cells[$k] // {s: 0, n: 0}) | (.s / (.n + 200)); ($G | map(. as $r | {seg: ["ALL", $r.sp, ($r.sp + "_" + $r.sh), $r.cls], y: $r.y, p: [$r.a, (($r.a + off($r.sp + "|" + $r.cls))|cl), (($r.a + off($r.sp + "|" + $r.sh))|cl), (($r.a + off($r.sp + "|" + $r.cls + "|" + $r.sh))|cl), (($r.a + off("sh|" + $r.sh))|cl)], test: ($r.d >= "2026-12-01")})) as $P | .acc = (reduce ($P[] | select(.test)) as $p (.acc; reduce $p.seg[] as $sg (.; .[$sg] = ((.[$sg] // {n: 0, y: 0, b: [0,0,0,0,0], q: [0,0,0,0,0]}) | .n += 1 | .y += $p.y | .b = ([.b, $p.p] | transpose | map(.[0] + (($p.y - .[1]) * ($p.y - .[1])))) | .q = ([.q, $p.p] | transpose | map(.[0] + .[1])))))) | .cells = (reduce $G[] as $r (.cells; reduce (($r.sp + "|" + $r.cls), ($r.sp + "|" + $r.sh), ($r.sp + "|" + $r.cls + "|" + $r.sh), ("sh|" + $r.sh)) as $k (.; .[$k] = ((.[$k] // {s: 0, n: 0}) | .s += ($r.y - $r.a) | .n += 1))))) | .acc
```

The date-clustered error of the NHL gain collects `db = (y − a)² − (y − p)²` per NHL test row in the same loop and applies the `cse` formula to `db`.

**Blocks by position [5.2].** Tickets with every ask present, holding both `k >= 2` and `k == 1` legs:

```
group_by(.tk) | map(select(all(.[]; .sp != "cwbb" and .a != null))) | map({ld: .[0].ld, A: map(select(.k >= 2)), B: map(select(.k == 1))} | select((.A|length) > 0 and (.B|length) > 0) | {ld, mA: (.A|map(1 - .y)|add), mB: (.B|map(1 - .y)|add), pA: (reduce (.A[]|.a) as $x (1; . * $x)), pB: (reduce (.B[]|.a) as $x (1; . * $x))})
```

Blocks by class [5.1] use `core = cls in (PROT_YES, YES_PROP)` and everything else as the second block, on tickets with no women's college leg; expected values only on tickets where both blocks have every ask.

**Price replay [6].** Per ticket with every leg priced and graded and `length == .n`: `A` = product of asks, `c = stake / contracts`, `P = (1.07 − sqrt(1.1449 − 0.28·c)) / 0.14`, `lr = ln(P / A)`, `gap = P − A`, zone by `1 / A` (25, 100, 300). Quantile: `def q($p): sort | .[(((length - 1) * $p)|floor)];`. Train = slate before 2026-12-11, test = on or after.

**Dabble [3.8].** `cat R/CLA-111_scripts/wf_legs.jsonl R/CLA-112_scripts/slip_legs.jsonl | jq -c -n`: build `{y, p}` by key from rows that have `k`; slip rows with `size == 16` and an event id get key `date|player|stat|line|side`; legs per event per slip gives `k`; one row per key at its smallest `k`; solo = 1. `slip_legs.jsonl` carries no result field of its own (`res` is null on every row).

## Check values

| Quantity | Value |
|---|---|
| Unique legs in `legs_depth.jsonl` | 5,356 |
| Tickets with no women's college leg | 560 (284 mixed, 177 NO and tail only, 99 YES only) |
| Solo legs outside NCAAB (CLA-175 figure reproduced) | n 230, ask 90.3, hit 94.3, +4.0 (SE 1.9) |
| NHL by depth `k1 / k2-3 / k4-6 / k7+` | +7.5 (2.5) / +4.0 (0.9) / −1.1 (1.5) / −0.8 (1.0); n 93 / 275 / 294 / 428 |
| NBA by depth | +1.1 / +0.2 / +0.1 / −0.5; n 110 / 546 / 1,389 / 2,151 |
| NHL shallow against deep | 352 against 495, gap +5.5 (SE 1.0), within-date +5.9, 10 of 14 dates |
| NHL shallow against deep, Dec 1–26 | 170 against 359, gap +5.1 (SE 1.3) |
| Five sports shallow against deep, to Nov 30 / Dec 1–26 | +3.4 (0.9) / +0.7 (1.6) |
| Walk-forward Brier, all legs (n 3,738) | ask 0.08990; sport × class 0.08992; sport × depth 0.08992; sport × class × depth 0.08989 |
| Walk-forward Brier, NHL (n 529) | ask 0.08619; sport × depth 0.08581; gain 0.00038 (SE 0.00028), 9 of 11 dates |
| NHL top pick by stored edge (through Dec 25) | n 93, +7.7 (SE 2.7); ranks 4+ n 146, +0.1 (2.1) |
| Tracker pool, NHL points NO at 85–99c, Dec 3–21 | placed shallow 90: +2.3 (0.9); placed deep 89: −5.3 (3.3); unplaced 914: −1.6 (1.0) |
| Dec 26 NHL shallow | 37 of 38 at 89.9c |
| Dabble unique legs, solo against stacked | 120 against 363; hit 80.0 against 70.0; gap vs engine +7.3 (3.7); to Nov 30 −1.6, December +16.7 |
| Stack and solo blocks (224 tickets) | stack clean 8 (13.1 expected); solo clean 107 (111.7); lost to solo only 5, stack only 104, both 112 |
| YES and NO/tail blocks (244 tickets with asks) | YES clean 73 (76.7 expected); NO/tail clean 27 (19.7); won 2 (5.8) |
| Priced tickets by zone | 59 / 65 / 65 / 152 (under 25x, 25–100x, 100–300x, 300x+) |
| Frozen floor-gap thresholds (before Dec 11) | 100–300x: P80 $0.00456; 300x+: P80 $0.00155, P90 $0.00227 |
| `gap > $0.0012` fire rate at 100x+ after Dec 11 | 37 of 80 |
| Placed legs at 97c+ by fold | F1 123: −3.8 (1.8); F3 136: −0.2 (0.9); H 31: +1.8 |
| `*PROT` YES at 95c+ | F3 65 of 66; H 49 of 51 |

## Traps met

- A leg that sits on several tickets at different depths appears in several depth buckets unless it is reduced to one depth first; the gradient table counts it per bucket, the gap tables use the shallowest depth.
- The solo excess is confined to asks of 85c and above. Block tables that include legs below 85c will not show it.
- In `to_entries | map(...)`, `length` is the entry object's length; capture the group length with `length as $kk` before `to_entries`.
- A `reduce` nested inside the update of an outer `reduce` needs one more closing parenthesis than the CLA-175 walk-forward program; the error message is "unexpected end of file".
- The tracker panel's ask is the last quote before puck drop, not the ask at placement; do not mix the two in one table.
