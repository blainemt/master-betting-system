# CLA-494 scripts: booster pair orientation (follow-through on CLA-451)

Support files for `../cla-494_failure_mode_and_post_mortem_review_follow_through_on_report.md`.

Research only. No SQLite database, network call, RFQ, order, production edit, daemon action or commit. No result for a game dated Dec 27, 2026 or later was read: every program filters `d < "2026-12-27"` or reads `tl2.jsonl`, whose last slate is Dec 26. `data/real_kalshi_combos.jsonl` was only grepped for the string `1MISS` and for `collection` values.

**What ran.** `python3`, `jq -f` and `jq --slurpfile` were refused in this runner. Every number comes from inline `jq` run on Dec 27–28, 2026 (PT). Two inputs are combined by `cat a b | jq -s` and told apart by a field (`cos`). `cla494_pair_orientation_audit.py` is a stdlib port of the pair logic. It has **not been executed**. Its first run should be `python3 cla494_pair_orientation_audit.py --selftest`.

## Inputs (read-only)

| File | Rows used | Use |
|---|---:|---|
| `CLA-206_scripts/tl2.jsonl` | 18,202 ticket-legs, 561 tickets (Sep 23 – Dec 26) | Placed booster legs and pairs |
| `CLA-085_scripts/nba_feat.jsonl` | 344 NBA games, Oct 20 – Dec 25 | Closing spread and total, final score (`mres`, `tres`) |
| `CLA-061_scripts/feat.jsonl` | 2,233 NCAAB games, Nov 1 – Dec 23 | Same, research only (NCAAB is retired from live tickets) |
| `CLA-086_scripts/nfl_feat.jsonl` | 7,473 NFL games, 1999 – Dec 25, 2026 | `sp` (home line, positive = home favoured; sign verified: mean `mres` +0.09), `tl` total |
| `CLA-084_scripts/feat.jsonl` | 4,535 NHL games, Oct 2023 – Dec 22, 2026 | No closing lines: home orientation, league-mean total `lm` |

## Saved outputs

| File | Rows | Content |
|---|---:|---|
| `placed_pairs.jsonl` | 608 | Unique (slate, pair) core-5 same-game booster pairs on placed tickets, with `cos`, asks `aa`/`ab`, outcomes `ya`/`yb`, `bm` (both missed), `em` (independent expectation), `pmix`/`pany` (period-market flags) |
| `ticket_pairs.jsonl` | 561 | One row per ticket: `n`, `priced`, `price`, `slp` (Σ ln ask), `npos`, `nnest`, `nzero`, `nneg`, `pairs` |
| `u_nba.jsonl`, `u_cbb.jsonl`, `u_nfl.jsonl`, `u_nhl.jsonl` | 344 / 2,233 / 7,473 / 4,535 | `{sp, d, mres, tres}` per game |
| `universe_pairs.jsonl` | 168 | NBA, NCAAB, NFL × miss level (0.15, 0.10) × 28 leg-type pairs: thresholds `qa`/`qb` from the training window, test-window marginals, `both`, `exp` |
| `u1_universe_pairs.jq` | — | Readable multi-line copy of the universe program (the inline single-line version below is what ran) |
| `cla494_pair_orientation_audit.py` | — | Shadow audit port with `--selftest`. Not executed |

## Leg miss-direction vector (all programs)

`vec`: `team` = last ticker segment with trailing digits removed. Spread NO on T → `{t:T, o:+1, x:-1}`, spread YES → `{o:-1, x:+1}`, team total NO → `{o:+1, x:0}`, team total YES → `{o:-1, x:0}`, game total NO → `{t:"", o:+1, x:+1}`, YES → `{o:-1, x:-1}`. `pcos(A;B)`: if either team is empty or the teams match, dot = `A.o*B.o + A.x*B.x`; otherwise dot = `A.o*B.x + A.x*B.o`; divide by the norms. Classes: nested ≥ 0.9, pos 0.5–0.9, zero −0.5 to 0.5, neg ≤ −0.5.

## Programs (run inline between single quotes)

Q1 → `placed_pairs.jsonl` (`jq -s -c '<Q1>' CLA-206_scripts/tl2.jsonl`):

```
def vec: (.m|split("-")|last) as $sfx | ($sfx|sub("[0-9.]+$";"")) as $t | if .c7=="game_total" then {t:"", o:(if .s=="no" then 1 else -1 end), x:(if .s=="no" then 1 else -1 end)} elif .c7=="team_total" then {t:$t, o:(if .s=="no" then 1 else -1 end), x:0} else {t:$t, o:(if .s=="no" then 1 else -1 end), x:(if .s=="no" then -1 else 1 end)} end; def per: (.ser|test("1H|1Q|2H")); map(select(.a!=null and .cls=="TAIL" and .sp!="cbb") | . + {v:vec, pr:per}) | group_by([.tk,.g]) | map(select(length>=2) | . as $x | [range(0;length) as $i | range($i+1;length) as $j | ($x[$i].v) as $A | ($x[$j].v) as $B | (if ($A.t=="" or $B.t=="" or $A.t==$B.t) then ($A.o*$B.o + $A.x*$B.x) else ($A.o*$B.x + $A.x*$B.o) end) as $dot | ((($A.o*$A.o+$A.x*$A.x)*($B.o*$B.o+$B.x*$B.x))|sqrt) as $nn | {tk:$x[$i].tk, ld:$x[$i].ld, sp:$x[$i].sp, g:$x[$i].g, ma:$x[$i].m, sa:$x[$i].s, mb:$x[$j].m, sb:$x[$j].s, k:([$x[$i].m+":"+$x[$i].s,$x[$j].m+":"+$x[$j].s]|sort|join("+")), fa:($x[$i].c7+"_"+$x[$i].s), fb:($x[$j].c7+"_"+$x[$j].s), cos:($dot/$nn*100|round/100), pmix:($x[$i].pr != $x[$j].pr), pany:($x[$i].pr or $x[$j].pr), aa:$x[$i].a, ab:$x[$j].a, ya:$x[$i].y, yb:$x[$j].y, bm:((1-$x[$i].y)*(1-$x[$j].y)), em:((1-$x[$i].a)*(1-$x[$j].a))}]) | add | group_by([.ld,.k]) | map(.[0])|.[]
```

Q2, class × window, sport, slate clusters (`jq -s -c` on `placed_pairs.jsonl`): add `cc` from `cos` (pos ≥ 0.5, neg ≤ −0.5), `per` (pre < 2026-12-01), then `group_by([.cc,.per])` → `[n, Σbm, Σem, Σ(1−ya·yb), Σ(1−aa·ab), slates]`; slate cluster SE = sqrt(Σ_slate (o−e)²). Game clusters: `group_by(.ld+.g)` instead of `.ld`.

Q3, universe build (one per sport, written to `u_*.jsonl`):

```
NBA:   select(.d<"2026-12-27" and .ou!=null and .sp!=null and .mres!=null) | {sp:"nba", d:.d, mres:.mres, tres:.tres}
NCAAB: select(.day<"2026-12-27" and .ou!=null and .sp!=null and .mres!=null and .tres!=null) | {sp:"cbb", d:.day, mres:.mres, tres:.tres}
NFL:   select(.d<"2026-12-27" and .sp!=null and .tl!=null and .hs!=null and .sp!=0) | (.hs-.as) as $hm | (if .sp>0 then {fm:$hm, fs:.sp} else {fm:(-$hm), fs:(-.sp)} end) as $f | {sp:"nfl", d:.d, s:.s, mres:($f.fm-$f.fs), tres:((.hs+.as)-.tl)}
NHL:   select(.d<"2026-12-27" and .hg!=null and .ag!=null and .lm!=null) | {sp:"nhl", d:.d, mres:((.hg-.ag)-0.2), tres:(.tot-.lm)}
```

Q4, universe pair lifts (`jq -s -c '<Q4>' u_nba.jsonl u_cbb.jsonl u_nfl.jsonl > universe_pairs.jsonl`). Train/test cut: NFL 2015-01-01, NBA and NCAAB 2026-12-01. NHL ran the same body on `u_nhl.jsonl` with the cut 2025-07-01 and a summary in place of the row output.

```
def L: [{n:"SPN",f:1,d:-1},{n:"SPY",f:-1,d:1},{n:"TON",f:1,d:1},{n:"TOY",f:-1,d:-1},{n:"FTN",f:1,d:0},{n:"FTY",f:-1,d:0},{n:"DTN",f:0,d:1},{n:"DTY",f:0,d:-1}]; def cut(s): if s=="nfl" then "2015-01-01" else "2026-12-01" end; map(. + {f:((.tres+.mres)/2), dd:((.tres-.mres)/2)}) | group_by(.sp) | map(. as $G | $G[0].sp as $sp | ($G|map(select(.d < cut($sp)))) as $TR | ($G|map(select(.d >= cut($sp)))) as $TE | [0.15, 0.10] | map(. as $pm | (L | map(. as $l | ($TR|map($l.f*.f + $l.d*.dd)|sort) as $r | $l + {q: ($r[(((1-$pm)*($r|length))|floor)])})) as $LQ | ($TE | map(. as $g | $LQ | map((.f*$g.f + .d*$g.dd) > .q))) as $M | ($TE|length) as $N | [range(0;8) as $i | range($i+1;8) as $j | ($LQ[$i]) as $A | ($LQ[$j]) as $B | (($A.f*$B.f+$A.d*$B.d) / ((($A.f*$A.f+$A.d*$A.d)*($B.f*$B.f+$B.d*$B.d))|sqrt) * 100 | round/100) as $cos | ($M|map(select(.[$i]))|length) as $na | ($M|map(select(.[$j]))|length) as $nb | ($M|map(select(.[$i] and .[$j]))|length) as $nab | {sp:$sp, pm:$pm, N:$N, ntrain:($TR|length), pair:($A.n+"+"+$B.n), cos:$cos, qa:$A.q, qb:$B.q, pa:($na/$N*1000|round/1000), pb:($nb/$N*1000|round/1000), both:$nab, exp:($na*$nb/$N*10|round/10)}]) | add) | add | .[]
```

Leg types: SPN = favourite does not cover a widened line (miss when the favourite-margin residual is high), SPY = favourite covers a shortened line, TON/TOY = game total NO Over / YES Over, FTN/FTY = favourite team total NO/YES, DTN/DTY = underdog team total NO/YES. Favourite score residual = (tres + mres)/2, underdog = (tres − mres)/2.

Q5, ticket replay: the CLA-451 P5 skeleton plus `vec`, `pcos` and
`def keepif(f): (map(select(.cls!="TAIL"))) + (map(select(.cls=="TAIL")|. + {v:vec})|group_by(.g)|map(sort_by(-.a) | reduce .[] as $L ([]; if all(.[]; (pcos(.v;$L.v)) as $c | ($c|f)) then . + [$L] else . end))|add // []); def g2: keepif(. < 0.5); def h1: keepif(. > -0.5);`
Rule sets: `B` = P96 + no NCAAB boosters; `GC1` = CLA-451 one booster per game; `GC2` = drop a booster that forms a pos or nested pair with a higher-ask booster already kept; `H1` = the same for neg pairs; `W1` = drop core-5 spread NO under 90c.

Q6, combo markup: on priced tickets with a price, `mk = ln(price) − Σ ln ask`; OLS of `mk` on legs, then the residual on `npos` (slope, SE from the residual variance with N − 3 degrees of freedom).

Q7, W1 split: `cat placed_pairs.jsonl tl2.jsonl | jq -s -c` (pairs carry `cos`, legs do not); a leg is `inpos` if it appears in a pos pair on its slate; unique core-5 spread NO legs; SE clustered by game (`.ld+.g`).

Q8, out-of-sample pair model on `placed_pairs.jsonl`: `pj = min(λ·em, min(pa,pb))` with λ = 1/max(p) nested, `min(3.6·(0.15/max(√(pa·pb),0.03))^0.91, 1/max(p))` pos, 1 zero, 0 neg; Brier and log loss (floor 0.0005) of `bm` against `em` and `pj`.

## Check values

| Quantity | Value |
|---|---|
| Placed unique same-game core-5 pairs | 608 (same as CLA-451); by class nested 37 / pos 138 / zero 302 / −0.71 112 / −1 19 |
| Both missed, pos + nested | 23 against 4.3 expected |
| Both missed, neg | 0 against 2.8 expected |
| Game-clustered excess, pos + nested | +18.7, SE 6.2, 60 games |
| CLA-451 parity, P5 `all B+GC1+W1` | 413 tickets, 51 clean (45.0), 108 ≤1 miss (98.2), −ln 4.17 |
| Universe NFL, pos class, 15% | 1,799 both against 454.4 (3,263 test games) |
| Markup slope per pos pair | −0.028, SE 0.047 (186 tickets) |
| Q8 Brier, all placed pairs | independent 0.0516; λ model 0.0486 |
