# CLA-451 scripts: booster-leg counts post-mortem

Support files for `../cla-451_failure_mode_and_post_mortem_review_2_booster_leg_counts.md`.

Research only. No SQLite database, network call, RFQ, order or production edit. No result for a game dated Dec 27, 2026 or later was read: every input stops at slate date 2026-12-26.

**What ran.** `python3` was refused in this runner (checked at the start of the session). Every number in the report comes from single-line inline `jq` programs run on 2026-12-27 between 10:38 and 10:45 PM PT by the wall clock. `cla451_booster_count_audit.py` is a stdlib port of the same logic. It has **not been executed**. Its first run should be `python3 cla451_booster_count_audit.py --selftest`, then `--replay` compared with the check values below.

## Inputs (read-only)

| File | Rows | Use |
|---|---:|---|
| `CLA-206_scripts/tl2.jsonl` | 18,202 ticket-legs, 561 tickets, Sep 23 – Dec 26 | Main panel: `tk`, `ld` (slate), `ts`, `m`, `s`, `a` (ask, null on 3,512 rows), `y` (1 hit, 0 miss), `sp`, `ser`, `g`, `cls`, `c7` |
| `CLA-088_scripts/legs_all.jsonl` | 1,425 Dabble slip legs | Dabble side-mix check |
| `../../discovery/all_sport_booster_universe.md` | — | GB-145 booster definition (80–98c, size ≥5, spread ≤5c) |

Booster definition used here: `cls == "TAIL"` in `tl2` (series contains TOTAL, TEAMTOTAL or SPREAD and is not `*PROT`), split by `c7` (`game_total`, `team_total`, `spread`) and side. NCAAB (`sp == "cbb"`) is reported separately because it is retired from live tickets.

## Saved output

- `tickets.jsonl`: 561 rows, one per ticket: `n`, `miss`, `priced`, `nb` (booster legs), `nbno`, `cnt` and `mis` (legs and misses by class), `em` (expected misses at ask), `lpost` (sum of −ln ask), `lpost_b` (booster part).

## Programs (bodies pasted inline between single quotes; `jq -f` is refused here)

P1, ticket extract (`jq -s -c '<P1>' CLA-206_scripts/tl2.jsonl > tickets.jsonl`):

```
map(. + {b:(if .cls=="TAIL" then ("TAIL_" + (.s|ascii_upcase)) else .cls end)}) | group_by(.tk) | map({tk:.[0].tk, ld:.[0].ld, ts:((.[0].ts // "")|sub(" ";"T")), stake:.[0].stake, price:.[0].price, n:length, miss:(map(select(.y==0))|length), priced:(all(.a!=null)), sports:(map(.sp)|unique), cbb:(any(.sp=="cbb")), nb:(map(select(.cls=="TAIL"))|length), nbno:(map(select(.b=="TAIL_NO"))|length), cnt:(group_by(.b)|map({key:.[0].b, value:length})|from_entries), mis:(map(select(.y==0))|group_by(.b)|map({key:.[0].b, value:length})|from_entries), em:(map(1-(.a//0))|add), lpost:(map(-((.a//1)|log))|add), lpost_b:(map(select(.cls=="TAIL")|-((.a//1)|log))|add // 0)})|.[]
```

P2, excess misses per class per unit of log multiplier (report table 3.1):

```
map(select(.a!=null) | . + {fam:(if .cls=="TAIL" then ((if .c7=="spread" then "spread" else "total" end) + "_" + .s + (if .sp=="cbb" then "_cbb" else "" end)) else .cls end)}) | group_by(.fam) | map([.[0].fam, length, (map(1-.a)|add|round), (map(select(.y==0))|length), ((map(select(.y==0))|length) - (map(1-.a)|add)|round), (map(-(.a|log))|add|round), (((map(select(.y==0))|length) - (map(1-.a)|add)) / (map(-(.a|log))|add) * 100 | round/100)])|.[]
```

P3, unique booster legs by core-5/NCAAB × family × period × band with slate-clustered SE (table 3.2): first ticket-leg per `[ld, m]`; SE = sqrt(Σ_slate (r_s − gap·n_s)²)/N.

```
def gs: . as $g | ($g|group_by(.ld)|map({n:length, r:(map(.y-.a)|add)})) as $c | ($g|length) as $n | ($c|map(.r)|add/$n) as $gap | [$n, ($g|map(.y)|add/$n*1000|round/10), ($g|map(.a)|add/$n*1000|round/10), ($gap*1000|round/10), (($c|map(pow(.r - $gap*.n;2))|add|sqrt)/$n*1000|round/10), ($c|length), ($g|map(pow(.y-.a;2))|add/$n*10000|round/10000)]; map(select(.a!=null and .cls=="TAIL") | . + {fam:((if .c7=="spread" then "spread" else "total" end) + "_" + .s), per:(if .ld<"2026-12-01" then "pre" else "dec" end), band:(if .a<0.90 then "<90" else "90+" end), cb:(if .sp=="cbb" then "cbb" else "core5" end)}) | group_by([.ld,.m]) | map(sort_by(.ts)|.[0]) | [ (group_by([.cb,.fam,.per,.band])[]|[.[0].cb,.[0].fam,.[0].per,.[0].band]+gs), (group_by([.cb,.fam])[]|[.[0].cb,.[0].fam,"all","all"]+gs) ]|.[]
```

P4, same-game core-5 booster pairs, unique by slate and pair (table 4.1):

```
map(select(.a!=null and .cls=="TAIL" and .sp!="cbb")) | group_by([.tk,.g]) | map(select(length>=2) | . as $x | [range(0;length) as $i | range($i+1;length) as $j | {ld:$x[$i].ld, sp:$x[$i].sp, k:([$x[$i].m,$x[$j].m]|sort|join("+")), ki:([($x[$i].c7+"_"+$x[$i].s),($x[$j].c7+"_"+$x[$j].s)]|sort|join("+")), bm:((1-$x[$i].y)*(1-$x[$j].y)), em:((1-$x[$i].a)*(1-$x[$j].a)), any:(1 - $x[$i].y*$x[$j].y), eany:(1 - $x[$i].a*$x[$j].a)}]) | add | group_by([.ld,.k]) | map(.[0]) | [ ["unique_pairs", length, (map(.bm)|add), (map(.em)|add*10|round/10), (map(.any)|add), (map(.eany)|add*10|round/10), (map(.ld)|unique|length)], ["pre", (map(select(.ld<"2026-12-01"))|[length,(map(.bm)|add),(map(.em)|add*10|round/10)])], ["dec", (map(select(.ld>="2026-12-01"))|[length,(map(.bm)|add),(map(.em)|add*10|round/10)])], (group_by(.sp)|map([.[0].sp,length,(map(.bm)|add),(map(.em)|add*10|round/10)])), (group_by(.ki)|map([.[0].ki,length,(map(.bm)|add),(map(.em)|add*10|round/10)])|sort_by(-.[1])|.[0:6]), ["slate_cluster_var", (group_by(.ld)|map({o:(map(.bm)|add), e:(map(.em)|add)})|[length, (map(.o-.e)|add*10|round/10), (map(pow(.o-.e;2))|add|sqrt*10|round/10)])] ]|.[]
```

P5, ticket replay of rule sets on fully priced tickets (tables 5.1–5.2). `pb` is the Poisson-binomial distribution of misses; `p0` = P(clean), `p1` = P(at most one miss).

```
def pb: reduce .[] as $p ([1]; . as $d | [range(0; ($d|length)+1)] | map(. as $i | (($d[$i] // 0) * $p) + (if $i>0 then ($d[$i-1]) * (1-$p) else 0 end))); def p96: map(select(.cls!="PROT_YES" or .a>=0.96)); def g1: (map(select(.cls!="TAIL"))) + (map(select(.cls=="TAIL"))|group_by(.g)|map(sort_by(-.a)|.[0])); def veto($r): if $r=="B" then p96|map(select(.cls!="TAIL" or .sp!="cbb")) elif $r=="B+G1" then p96|map(select(.cls!="TAIL" or .sp!="cbb"))|g1 elif $r=="B+G1+W1" then p96|map(select(.cls!="TAIL" or (.sp!="cbb" and (.c7!="spread" or .s!="no" or .a>=0.90))))|g1 else . end; group_by(.tk) | map(select(all(.a!=null))) | . as $T | ["pre","dec","all"] | map(. as $pp | ($T|map(select(if $pp=="pre" then .[0].ld<"2026-12-01" elif $pp=="dec" then .[0].ld>="2026-12-01" else true end))) as $TT | ["B","B+G1","B+G1+W1"] | map(. as $r | ($TT|map(veto($r) | (map(.a)|pb) as $d | {miss:(map(select(.y==0))|length), p0:$d[0], p1:($d[0]+($d[1]//0)), lm:(map(-(.a|log))|add // 0), n:length, nb:(map(select(.cls=="TAIL"))|length)})) as $R | [$pp, $r, ($R|length), ($R|map(.n)|add/length*10|round/10), ($R|map(.nb)|add/length*10|round/10), ($R|map(select(.miss==0))|length), ($R|map(.p0)|add*10|round/10), ($R|map(select(.miss<=1))|length), ($R|map(.p1)|add*10|round/10), ($R|map(.lm)|add/length*100|round/100)]))|.[]|.[]
```

The other rule sets in the report (`none`, `nob`, `b93`, `b90k2`, `noprot96`, `nob_noprot96`, `W1`, `W1b`, `F90`, `NOCBB_B`, `P96+…`, the K-cap grid) use the same skeleton with a different `veto`/`sel` branch; the branch bodies are quoted in report section 5.

## Check values (for the Python parity test)

| Quantity | Value |
|---|---|
| Tickets / ticket-legs / fully priced tickets | 561 / 18,202 / 413 |
| Tickets with ≥1 booster | 293 |
| Clean tickets / tickets with ≤1 miss (all 561) | 10 / 50 |
| Booster misses / all misses | 626 / 3,094 |
| Unique core-5 same-game booster pairs | 608; both missed 33 against 15.2 expected; slate-clustered excess 17.8, SE 9.1, 21 slates |
| P5 `all` `B+G1+W1` | 413 tickets, 51 clean (45.0 predicted), 108 with ≤1 miss (98.2 predicted), mean −ln multiplier 4.17 |
| P2 `PROT_YES` row | 2,222 legs, 221 expected misses, 350 realised, +129, 238 log-units, 0.54 |
| P2 `spread_no` (core 5) row | 418 legs, 66 expected, 83 realised, +17, 73 log-units, 0.23 |
