# CLA-101 scripts and extracts

Everything was run on 2026-12-26 as single-line inline `jq` (the runner refuses `python3`, `duckdb` and `jq -f`). Paths are relative to the repo root. Nothing here opens a database or the network.

## Files

- `lg.jsonl` — one row per `leg_grades` row of `data/real_kalshi_combos.jsonl` (combo tickets only): ticket ticker, tag, grading time, counts, and legs `{m market_ticker, s side, a side_ask, p calibrated p, o outcome, sp sport, ser series}`.
- `meta.jsonl` — one row per non-grading row: ticket ticker, tag, stake, contracts, target multiple, timestamps, won, pnl.
- `tickets.jsonl` — the join: 556 combo tickets (528 fully graded), Sep 23 – Dec 26. Fields: `tk`, `tag`, `gc` graded complete, `nl/nh/nm/nv/nu`, `stake` (all-in dollars), `contracts` (= payout in dollars), `tm` (tag's target; not always a multiple), `ts`, `ld` (modal game date of the legs = slate), `legs[]` with `m, s, a, p, o, sp, ser, d` (game date), `g` (game key), `u` (player or line segment).
- `ladder_allocator.py` — prototype of report sections 5 and 6. **Not executed.**

## Builds

```
grep '"row_type"' data/real_kalshi_combos.jsonl | jq -c 'select(.ticket_type == "combo") | {tk: .ticker, tag, ga: .graded_at, gc: .graded_complete, nl: .n_legs, nh: .n_hit, nm: .n_miss, nv: .n_void, nu: .n_unfinalized, ft: .floor_tier, legs: (.legs | map({m: .market_ticker, s: .side, a: .side_ask, p: (.p_cal // .cal_use // .model_p), o: .outcome, sp: .sport_from_series, ser: .series}))}' > lg.jsonl

grep -v '"row_type"' data/real_kalshi_combos.jsonl | jq -c '{tk: (.ticker // .market_ticker), mtag: .tag, stake: (.stake // .stake_allin // .allin // .all_in), contracts, tm: (.target_multiple // .multiplier), pm: .posted_mult, fm: .filled_allin_mult, ts: (.ts_pt // .placed_at // .created_time), sd: .slate_date, won, pnl, prot: (.protected_legs // null)} | select(.tk != null)' > meta.jsonl
```

`tickets.jsonl` = `cat lg.jsonl meta.jsonl | jq -s -c 'group_by(.tk) | …'`: per ticket take the last grading row sorted by `[gc == true, graded_at]`, the first positive stake and contracts among the other rows, the earliest timestamp, and `ld` as the modal leg date parsed from the second ticker segment (`26DEC23…` → `2026-12-23`).

Standard filter for every table: `select(.gc == true and (.legs|any(.sp == "cwbb")|not))` (527 tickets). A leg row counts when `o` is `hit` or `miss`.

## Programs and golden values

Leg key is `m + ":" + s`. `k` = number of tickets of the slate (`ld`) holding the leg.

**Slate audit (report 2.1).** Group by `ld`, keep slates with 2+ tickets. Greedy cover of dead tickets by missed legs:

```
def cover($U; $dead): reduce range(0; 60) as $i ({left: $dead, picks: []}; if (.left|length) == 0 then . else .left as $L | ($U | map(. + {c: ([.tks[] | select(IN($L[]))] | length)}) | max_by(.c)) as $b | {left: ($L - $b.tks), picks: (.picks + [$b.c])} end) | .picks;
```

Golden: 55 slates, 516 tickets, $1,272.25, 16,240 rows, 9,644 distinct legs, 3,471 on 2+ tickets, 1,691 missed legs, 2,802 breaks, 506 dead, 36 one-miss, top-1 196, top-2 303, cover 267.

**Wave audit (2.2).** `fam = tag | sub("_?[0-9]+[Xx]?[A-Za-z]?$"; "")`, group by `[ld, fam]`, keep 3+ tickets. Golden: 62 waves, 363 tickets, $842.44, 11,308 rows, 7,647 distinct legs, 2,166 shared, 177 core legs, 10 waves with a core miss, 33 waves where one leg broke half or more, 1,987 breaks, 1,009 through shared legs.

**Dead-ticket classes (2.3).** For each dead ticket list `k` of its missed legs. Golden: 189 all-shared ($455.44), 113 all-own, 204 mixed; 36 one-miss, 23 of them shared ($62.50 stake, $2,094.47 contracts); median misses 5.

**Reuse against ask (2.5).** Unique `[ld, leg]` rows with `a` in (0.03, 0.995); date-clustered SE:

```
def cse: (group_by(.d) | map({s: (map(.y - .a)|add), n: length})) as $C | ($C|map(.n)|add) as $N | (($C|map(.s)|add)/$N) as $e | ($C|length) as $D | {n: $N, dates: $D, diff_pp: ($e*1000|round/10), se_pp: (((($C|map((.s - $e*.n)*(.s - $e*.n))|add) * $D/($D - 1))|sqrt)/$N*1000|round/10)};
```

Golden: k=1 n 4,989 0.0 (0.6); k=2 1,507 −0.6 (0.9); k≥3 1,252 −1.5 (1.0). `*PROT` YES: n 585, ask 0.876, hit 0.810, −6.5 (0.8).

**Walk-forward calibration, placed legs (4.1).** Test dates = `$dates[5:]`; class offset `Σ(y − a)/(n + 200)` over `select(.d < $d)`. Golden: 38 test dates, 7,361 legs; Brier ask 0.11799, class offset 0.11790, plus reuse offset 0.11796; calibrated p on its subset (5,479) 0.11794 against ask 0.11397.

**Walk-forward band offsets, tracker legs (4.2).** `CLA-087_scripts/tracked.jsonl`, ask 0.75–0.96, bands 75–85 / 85–90 / 90–93 / 93–96. Golden: 14 test dates, 10,049 legs, Brier 0.1239 both; band 93–96: n 1,679, ask 0.9428, p 0.9262, hit 0.9238.

**Pool depth (4.3).** One row per `[d, pl]` (`max_by(.ask)`), ranked by `[0 - .ask, .tk]`. Golden: 3,070 rows; ranks 1–30 n 555 ask 0.949 hit 0.917; 131+ n 1,057 ask 0.859 hit 0.882.

**Switch or tighten, YES (4.4).** As the CLA-087 NO program with `side == "yes"`, `S` = lowest rung index with ask 0.85–0.96, `T` = index + 1. Golden: n 712, S 0.9115, T 0.7388, A 0.9213, S missed 63, T hit 0 of those, A hit 61, both-miss 0.0885 against 0.0028.

**Ladder replay (4.5).** Targets `[0.0093, 0.0037, 0.0018, 0.0009]`.

```
def build($C; $K; $targets): reduce $targets[] as $tg ({tks: [], use: {}}; . as $st | (reduce $C[] as $c ({sel: [], prod: 1}; if .prod <= $tg then . elif (($st.use[$c.l] // 0) >= $K) then . else (.sel += [$c] | .prod = (.prod * $c.ask)) end)) as $r | {tks: (.tks + [{tg: $tg, prod: $r.prod, legs: $r.sel}]), use: (reduce $r.sel[] as $c (.use; .[$c.l] = ((.[$c.l] // 0) + 1)))}) | .tks;
def bal($C; $L; $th): reduce $C[] as $c ({need: $L, ov: {}, tks: [[],[],[],[]]}; (0 - ($c.ask|log)) as $w | . as $s | ([range(0;4) | select($s.need[.] > 0)] | sort_by([0 - ($s.need[.]/$L[.]), .])) as $open | if ($open|length) == 0 then . else $open[0] as $t1 | (first($open[1:][] | select((($s.ov[([$t1, .]|sort|tostring)] // 0) + $w) <= ($th * ([$L[$t1], $L[.]]|min)))) // null) as $t2 | (.tks[$t1] += [$c] | .need[$t1] -= $w) | if $t2 != null then (.tks[$t2] += [$c] | .need[$t2] -= $w | .ov[([$t1, $t2]|sort|tostring)] = ((.ov[([$t1, $t2]|sort|tostring)] // 0) + $w)) else . end end) | . as $f | [range(0;4) as $i | {tg: ((0 - $L[$i])|exp), prod: ((0 - ($L[$i] - $f.need[$i]))|exp), legs: $f.tks[$i]}];
def pany: . as $W | [range(1; 16) as $m | [range(0;4) | select((($m / pow(2; .))|floor) % 2 == 1)] as $idx | ([$W[$idx[]].legs[] | {l, ask}] | unique_by(.l) | map(.ask|log) | add // 0 | exp) as $p | (if ($idx|length) % 2 == 1 then $p else (0 - $p) end)] | add;
```

Run B candidates: `group_by(.d) | map(group_by(.pl) | map(max_by(.ask)) | sort_by([0 - .ask, .l]))`. Policies: nested `build(.; 4; …)`, pairs `build(.; 2; …)`, balanced `bal(.; $L; 0.3334)`, disjoint `build(.; 1; …)`.

Golden, waves with all four rungs at target: nested 15 waves, 5,465 rows, 1,545 legs, hit 0.9089, ask 0.9371, any-win 0.0088; pairs 13, 3,888, 2,018, 0.9030, 0.9241, 0.0110; balanced 11, 3,283, 1,785, 0.9041, 0.9236, 0.01438; disjoint 5, 1,157, 1,157, 0.8946, 0.9031, 0.0148. No ticket at target was alive under any policy.

## Traps

- `tm` is the tag's label, not always the payout multiple: the Dec 25 `D25_50 … D25_1000` tickets paid 2.6x–8.4x. Use `contracts / stake`.
- `contracts` equals the dollar payout if the ticket wins.
- Tickets that never reached target are short and survive more often. Count "alive" only among tickets at target; the first replay run mixed the two and made the disjoint policy look like it won.
- A balanced fill spreads legs evenly, so on a thin slate all four rungs fall short together. Decide the number of rungs first (report 6.3).
- Deduplicating stakes by value undercounts dollars when two tickets have the same stake.
- `side_ask` on `*PROT` legs was not checked against a quote tape.
