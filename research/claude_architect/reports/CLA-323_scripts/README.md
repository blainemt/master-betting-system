# CLA-323 reproduction notes: leg-selection rules from rebound-chance conversion % (catalog item NBA-01)

Run from the repo root. Read-only on `data/` and on other briefs' extracts; writes only into this folder. No SQLite, parquet or network source was opened. No result for a game on or after 2026-12-27 was opened.

**What ran and what did not.** `python3 -c "print(1)"` was refused at 3:30 PM PT on 2026-12-27, so every number in the report came from inline single-line `jq` programs. They are recorded below as run. The stage programs (`s1_leg_rules.jq`, `s2_ticket_lint.jq`), their fixtures and the Python port were packaged by a fork; see `README_stages.md`. The Python port has never been executed.

`R=research/claude_architect/reports`, `OUT=$R/CLA-323_scripts` (the real commands used absolute paths).

## Files written by the analysis passes

| File | Content |
|---|---|
| `pg323.jsonl` | 3,398 walk-forward player-games (28 test dates, 184 games): as-of `mu0, pmin, c20s, hot, cvp`, the scored game's `reb, min, sec, dc, oc, t, opp`, every floor rung with reference and binomial ladder probability (`fl`), and the chosen rungs `k90` (tightest even floor rung rated 0.90+), `ka90` (any parity), `kc90` (deepest even ceiling rung whose NO side is rated 0.90+) |
| `p1_rung_depth.json` | Chosen, tighter and safer rung hit rates |
| `p2_gate_explore.json` | Chosen floors by cushion, minutes, rating and position bands |
| `p3_pairs_same_game.jsonl` | Same-game pair correlations (floor/ceiling, teammate/opponent) |
| `p3b_cross_game.json` | Cross-game same-slate correlation and daily miss dispersion |
| `p4_miss_causes.json` | Cause split for the 62 missed chosen floors |
| `p5_cushion_lookup.jsonl` | Hit rate by cushion band for every rung 1 to 20, even and odd, with per-fold rates |
| `p5b_cushion_by_parity.json` | Anchor class by rung size and parity; Less-side classes |
| `p6_class_walkforward.json` | Class rates by fold, anchor-minus-rest contrast, walk-forward class lookup Brier |
| `r1_real_yes_gates.json` | Real Kalshi YES rebound legs by class, ask band, minutes |
| `r2_real_rung_depth.json` | Real legs: tightest 0.90+ rung against one rung tighter |
| `r3_real_pairs.jsonl` | Real-leg same-game pair correlations against the ask |
| `r4_real_brier.json` | Brier of ask, mid, production calibrated p and class rate on real YES legs |
| `r5_real_ask_by_anchor.jsonl`, `f2_fwd_dec26_ask_by_anchor.jsonl` | Real YES legs and Dec 26 legs cross-tabbed by ask band (under 90c, 90-95c, 96c+) and anchor class; same filters as R1 and F1, grouped by `[src or prot, band, cushion >= 3]` |
| `shadow_legrules_dec27_1157_fixed.jsonl`, `d27_ticket_lint_fixed.json` | The fork's fixed stages run by the main thread on the real pool and receipts; identical to the final outputs on every compared field |
| `t2_ticket_structure.json` | Rebound legs per placed ticket (Dec 1-23) and same-player stacks |
| `f1_fwd_dec26_classes.json` | Dec 26 forward-day legs by class |
| `shadow_legrules_dec27_1157.jsonl` | Stage S1 output on the 11:57 AM PT pre-game pool, schema `cla323.nba01.legrules.v1` |
| `d27_ticket_lint.json` | Stage S2 output on the 28 receipts of Dec 27 (pre-result) |

## Shared definitions

```
def cs(f; g): length as $n | (if $n == 0 then [null, null] else ((map(f) | add) / $n) as $m | (group_by(g) | map((map(f) | add) - length * $m)) as $d | ($d | length) as $C | [$m, (if $C < 2 then null else ((($d | map(. * .) | add) * $C / ($C - 1) | sqrt) / $n) end)] end); def r4: if . == null then null else (. * 10000 | round) / 10000 end; def c4(f; g): cs(f; g) | map(r4); def mean(f): (if length == 0 then null else (map(f) | add / length | r4) end);
```

`cs(f; g)` returns the mean of `f` and its standard error clustered on `g` (slate date `.sd` on the walk-forward panel, `.dt` on real legs). `DEFS` below stands for this block.

Cushion: `xreb = pmin * 65 / 36 * c20s` (expected on-floor chances times shrunk conversion), `cushion = xreb / rung`. Classes: `ANCHOR` cushion 3+, `SUPPORT` 2 to 3, `THIN` under 2.

## P0. Player-game table

```
cat $R/CLA-228_scripts/hist228.jsonl $R/CLA-228_scripts/wf228.jsonl | jq -s -c '(map(select(has("sec"))) | reduce .[] as $r ({}; .[$r.g + "|" + $r.id] = $r)) as $H | map(select(has("rg"))) | group_by(.g + "|" + .id) | .[] | . as $rows | $H[.[0].g + "|" + .[0].id] as $h | ($rows | map(select(.rg == "floor" and .ev and .p >= 0.90)) | max_by(.k)) as $c | ($rows | map(select(.rg == "floor" and .p >= 0.90)) | max_by(.k)) as $ca | ($rows | map(select(.rg == "ceil" and .ev and (1 - .p) >= 0.90)) | min_by(.k)) as $cc | {g: .[0].g, id: .[0].id, sd: .[0].sd, b: .[0].b, pos: .[0].pos, mu0: .[0].mu0, pmin: .[0].pmin, c20s: .[0].c20s, hot: .[0].hot, cvp: .[0].cvp, t: $h.t, opp: $h.opp, n: $h.n, s: $h.s, reb: $h.reb, min: $h.min, sec: $h.sec, dc: $h.dc, oc: $h.oc, fl: [$rows[] | select(.rg == "floor") | {k, p, pb}], k90: ($c.k // null), p90: ($c.p // null), pb90: ($c.pb // null), ka90: ($ca.k // null), pa90: ($ca.p // null), kc90: ($cc.k // null), pc90: (if $cc == null then null else 1 - $cc.p end)}' > OUT/pg323.jsonl
```

Check: 3,398 rows; 1,088 with `k90` (2+: 775, 4+: 208, 6+: 93, 8+: 12); 3,344 with `kc90`; 28 dates; 184 games; no row without a box line.

## P1. Rung depth

```
jq -s -c 'DEFS map(select(.k90 != null)) | map(. as $r | . + {yc: (if .reb >= .k90 then 1 else 0 end), yt: (if .reb >= .k90 + 2 then 1 else 0 end), ysf: (if .reb >= .k90 - 2 then 1 else 0 end), pt: ([.fl[] | select(.k == $r.k90 + 2) | .p] | .[0]), psf: ([.fl[] | select(.k == $r.k90 - 2) | .p] | .[0]), k96: ([.fl[] | select(.k % 2 == 0 and .p >= 0.96) | .k] | max)}) | {n: length, chosen: c4(.yc; .sd), rated: mean(.p90), brier_chosen: mean((.p90 - .yc) * (.p90 - .yc)), tighter: c4(.yt; .sd), tighter_rated_n: (map(select(.pt != null)) | length), tighter_rated: (map(select(.pt != null)) | mean(.pt)), diff: c4(.yc - .yt; .sd), safer: (map(select(.k90 >= 4)) | {n: length, hit: c4(.ysf; .sd), chosen_same: c4(.yc; .sd), rated: mean(.psf)}), k96: (map(select(.k96 != null)) | {n: length, hit: c4((if .reb >= .k96 then 1 else 0 end); .sd), chosen_same: c4(.yc; .sd)}), byk: (group_by(.k90) | map({k: .[0].k90, n: length, rated: mean(.p90), hit: c4(.yc; .sd), tighter: c4(.yt; .sd)})), byfold: (group_by(.b) | map({b: .[0].b, n: length, rated: mean(.p90), hit: c4(.yc; .sd), tighter: c4(.yt; .sd)}))}' OUT/pg323.jsonl > OUT/p1_rung_depth.json
```

## P2. Gate exploration on chosen floors

```
jq -s -c 'DEFS def crb: if . >= 4 then "e 4+" elif . >= 3 then "d 3-4" elif . >= 2.5 then "c 2.5-3" elif . >= 2 then "b 2-2.5" else "a under 2" end; def pmb: if . >= 32 then "d 32+" elif . >= 28 then "c 28-32" elif . >= 22 then "b 22-28" else "a under 22" end; def pb: if . >= 0.96 then "c 0.96+" elif . >= 0.93 then "b 0.93-0.96" else "a 0.90-0.93" end; def st: {n: length, rated: mean(.p90), hit: c4(.yc; .sd), d: c4(.yc - .p90; .sd)}; map(select(.k90 != null)) | map(. + {yc: (if .reb >= .k90 then 1 else 0 end), xreb: (.pmin * 65 / 36 * .c20s)}) | map(. + {cr: (.xreb / .k90)}) | {cr: (group_by(.cr | crb) | map({b: (.[0].cr | crb)} + st)), pmin: (group_by(.pmin | pmb) | map({b: (.[0].pmin | pmb)} + st)), p: (group_by(.p90 | pb) | map({b: (.[0].p90 | pb)} + st)), pos: (group_by(.pos) | map({b: .[0].pos} + st)), cr_pmin: (group_by([(.cr >= 3), (.pmin >= 28)]) | map({cr3: (.[0].cr >= 3), pm28: (.[0].pmin >= 28)} + st)), cr_p: (group_by([(.cr >= 3), (.p90 >= 0.96)]) | map({cr3: (.[0].cr >= 3), p96: (.[0].p90 >= 0.96)} + st)), mu_k: (group_by(.mu0 - .k90 >= 4) | map({marg4: (.[0].mu0 - .[0].k90 >= 4)} + st))}' OUT/pg323.jsonl > OUT/p2_gate_explore.json
```

(The run also printed cushion and minutes quantiles.) Looks taken in this pass, for the multiple-testing ledger: cushion bands (4 cuts), minutes bands, rating bands, position, cushion x minutes, cushion x rating, mean-minus-rung margin. Seven looks; one rule kept (cushion 3+).

## P3. Same-game pairs

```
jq -s -c 'def r4: ...; [.[] | (if .k90 != null then {g, sd, t, id, ty: "F", e: ((if .reb >= .k90 then 1 else 0 end) - .p90), v: (.p90 * (1 - .p90)), m: (if .reb >= .k90 then 0 else 1 end), q: (1 - .p90)} else empty end), (if .kc90 != null then {g, sd, t, id, ty: "C", e: ((if .reb < .kc90 then 1 else 0 end) - .pc90), v: (.pc90 * (1 - .pc90)), m: (if .reb < .kc90 then 0 else 1 end), q: (1 - .pc90)} else empty end)] | group_by(.g) | map(. as $L | [range(0; ($L | length)) as $i | range($i + 1; ($L | length)) as $j | select($L[$i].id != $L[$j].id) | {g: $L[$i].g, ty: (([$L[$i].ty, $L[$j].ty] | sort | join("")) + (if $L[$i].t == $L[$j].t then "_same" else "_opp" end)), num: ($L[$i].e * $L[$j].e), den: (($L[$i].v * $L[$j].v) | sqrt), bm: ($L[$i].m * $L[$j].m), ebm: ($L[$i].q * $L[$j].q)}]) | flatten | group_by(.ty) | map((map(.num) | add) as $N | (map(.den) | add) as $D | ($N / $D) as $r | (group_by(.g) | map((map(.num) | add) - $r * (map(.den) | add)) | map(. * .) | add | sqrt) as $s | {ty: .[0].ty, pairs: length, games: (map(.g) | unique | length), r: ($r | r4), se: ($s / $D | r4), both_miss: (map(.bm) | add), exp_both_miss: (map(.ebm) | add | r4)}) | .[]' OUT/pg323.jsonl > OUT/p3_pairs_same_game.jsonl
```

`r` is the sum of residual products over the sum of the pair standard deviations; its standard error is clustered by game.

## P3b. Cross-game, same slate

```
jq -s -c 'def r4: ...; def legs(ty): [.[] | (if ty == "F" and .k90 != null then {g, sd, e: ((if .reb >= .k90 then 1 else 0 end) - .p90), v: (.p90 * (1 - .p90)), m: (if .reb >= .k90 then 0 else 1 end), q: (1 - .p90)} elif ty == "C" and .kc90 != null then {g, sd, e: ((if .reb < .kc90 then 1 else 0 end) - .pc90), v: (.pc90 * (1 - .pc90)), m: (if .reb < .kc90 then 0 else 1 end), q: (1 - .pc90)} else empty end)]; def xg: group_by(.sd) | map((group_by(.g) | map({E: (map(.e) | add), S: (map(.v | sqrt) | add)})) as $G | {sd: .[0].sd, n: length, games: ($G | length), miss: (map(.m) | add), emiss: (map(.q) | add), vsum: (map(.v) | add), num: (((($G | map(.E) | add) | . * .) - ($G | map(.E * .E) | add)) / 2), den: (((($G | map(.S) | add) | . * .) - ($G | map(.S * .S) | add)) / 2)}) | (map(.num) | add) as $N | (map(.den) | add) as $D | ($N / $D) as $r | {dates: length, legs: (map(.n) | add), r_cross_game: ($r | r4), se: ((map(.num - $r * .den) | map(. * .) | add | sqrt) / $D | r4), miss: (map(.miss) | add), emiss: (map(.emiss) | add | r4), disp_ratio: ((map((.miss - .emiss) * (.miss - .emiss)) | add) / (map(.vsum) | add) | r4), worst_days: (sort_by(.emiss - .miss) | .[0:4] | map({sd, n, miss, emiss: (.emiss | r4)}))}; {F: (legs("F") | xg), C: (legs("C") | xg)}' OUT/pg323.jsonl > OUT/p3b_cross_game.json
```

## P4. Miss causes

```
jq -s -c 'def r4: ...; map(select(.k90 != null and .reb < .k90)) | map(. + {es: (.pmin * 60), ch: (.dc + .oc)}) | map(. + {cause: (if .sec < 0.75 * .es and (.reb * .es / .sec) >= .k90 then "MINUTES" elif (.ch / .sec * 2160) < 55 and .ch > 0 and (.reb * (65 / 2160 * .sec) / .ch) >= .k90 then "CHANCES" else "CONVERSION" end), half: (.sec < 0.5 * .es)}) | {misses: length, by_cause: (group_by(.cause) | map({c: .[0].cause, n: length, under_half_minutes: (map(select(.half)) | length), mean_sec_ratio: (map(.sec / .es) | add / length | r4), mean_ch36: (map(.ch / .sec * 2160) | add / length | r4)})), under_half_all: (map(select(.half)) | length), sec_lt75: (map(select(.sec < 0.75 * .es)) | length), short_by_one: (map(select(.reb == .k90 - 1)) | length), short_by_two: (map(select(.reb == .k90 - 2)) | length), by_k: (group_by(.k90) | map([.[0].k90, length]))}' OUT/pg323.jsonl > OUT/p4_miss_causes.json
```

## P5, P5b. Cushion lookup over every rung

```
jq -s -c 'DEFS def crb: if . >= 4 then "k 4+" elif . >= 3 then "j 3-4" elif . >= 2.5 then "i 2.5-3" elif . >= 2 then "h 2-2.5" elif . >= 1.5 then "g 1.5-2" elif . >= 1 then "f 1-1.5" elif . >= 0.667 then "e 0.67-1" elif . >= 0.5 then "d 0.5-0.67" elif . >= 0.4 then "c 0.4-0.5" elif . >= 0.333 then "b 0.33-0.4" else "a under 0.33" end; [.[] | . as $r | (.pmin * 65 / 36 * .c20s) as $x | range(1; 21) as $k | {sd: $r.sd, b: $r.b, k: $k, ev: ($k % 2 == 0), cr: ($x / $k), y: (if $r.reb >= $k then 1 else 0 end)}] | group_by([.ev, (.cr | crb)]) | map({even: .[0].ev, band: (.[0].cr | crb), n: length, yes_hit: c4(.y; .sd), no_hit: (1 - (map(.y) | add / length) | r4), yes_by_fold: (group_by(.b) | map((map(.y) | add / length | r4)))}) | .[]' OUT/pg323.jsonl > OUT/p5_cushion_lookup.jsonl
```

P5b uses the same row expansion and reports: odd rung 1 with cushion 3 to 4; odd rungs 3+ with cushion 3+; even rungs with cushion 3+ by rung; any rung 2+ with cushion 3+; NO side at inverse cushion 3 to 5 and 2.5 to 3 (`OUT/p5b_cushion_by_parity.json`).

## P6. Classes by fold and walk-forward lookup

```
jq -s -c 'DEFS def cl: if . >= 3 then "ANCHOR" elif . >= 2 then "SUPPORT" else "THIN" end; map(select(.k90 != null)) | map(. + {yc: (if .reb >= .k90 then 1 else 0 end), cr: (.pmin * 65 / 36 * .c20s / .k90)}) | map(. + {kl: (.cr | cl), a3: (if .cr >= 3 then 1 else 0 end)}) | . as $A | {by_class: (group_by(.kl) | map({kl: .[0].kl, n: length, rated: (map(.p90) | add / length | r4), hit: c4(.yc; .sd), by_fold: (group_by(.b) | map([.[0].b, length, (map(.yc) | add / length | r4)]))})), diff_se: (group_by(.sd) | map({n1: (map(select(.a3 == 1)) | length), h1: (map(select(.a3 == 1) | .yc) | add // 0), n0: (map(select(.a3 == 0)) | length), h0: (map(select(.a3 == 0) | .yc) | add // 0)}) | (map(.n1) | add) as $N1 | (map(.n0) | add) as $N0 | ((map(.h1) | add) / $N1) as $p1 | ((map(.h0) | add) / $N0) as $p0 | (map(((.h1 - .n1 * $p1) / $N1 - (.h0 - .n0 * $p0) / $N0) | . * .) | add | sqrt) as $se | {diff: ($p1 - $p0 | r4), se: ($se | r4)}), wf_lookup: ([$A[] | select(.b >= 2) | . as $r | ($A | map(select(.b < $r.b and .kl == $r.kl))) as $prev | ($A | map(select(.b < $r.b))) as $pall | {sd: $r.sd, yc: $r.yc, p90: $r.p90, kl: $r.kl, pl: ((($prev | map(.yc) | add // 0) + 20 * 0.93) / (($prev | length) + 20)), pc: (($pall | map(.yc) | add) / ($pall | length))}] | {n: length, brier_lookup: (map((.pl - .yc) * (.pl - .yc)) | add / length | r4), brier_ladder: (map((.p90 - .yc) * (.p90 - .yc)) | add / length | r4), brier_const: (map((.pc - .yc) * (.pc - .yc)) | add / length | r4), by_class: (group_by(.kl) | map({kl: .[0].kl, n: length, lookup_p: (map(.pl) | add / length | r4), hit: c4(.yc; .sd)}))})}' OUT/pg323.jsonl > OUT/p6_class_walkforward.json
```

The run also printed an `anchor_minus_rest` field whose standard error was computed wrongly (it centred only the anchor arm). Use `diff_se`.

## R1 to R4. Real Kalshi legs (`CLA-138_scripts/legs138x.jsonl`)

Common filter: `.m == true and .side == "yes" and .ask != null and (.src == "prot" or (.bid != null and .ask - .bid < 0.05))`, then `unique_by([.src, .dt, .id, .k])`. Cushion on this file is `.N * .c20s / .k` (`N` is that file's expected chance count, built with the position chance rate and rounded, so it differs from `pmin * 65 / 36` by a few percent).

- R1 groups by source and ask band, by class, by 0.96 ask split, by minutes and by rung; statistic `{n, nd, ask, hit, d: c4(.hit - .ask; .dt), brier_ask}`.
- R2: `group_by([.dt, .id]) | map(sort_by(.k))`, chosen = `max_by(.k)` among rungs with ask 0.90+, tighter = the row at chosen + 2, safer = the row at chosen - 2 (none exists: the tracker panel holds at most two rungs per player-date).
- R3: `cat $R/CLA-228_scripts/hist228.jsonl $R/CLA-138_scripts/legs138x.jsonl | jq -s -c` with the team taken from the player's last row in `hist228.jsonl`; one leg per player, side and game (YES: tightest rung with ask 0.90+; NO: deepest); residual `hit - ask`; same pair statistic as P3.
- R4: adds `.hit != null and .cp != null and .bid != null`; `mid = (ask + bid) / 2`; `q = band_rate(cushion)` with `band_rate` = 0.983 / 0.934 / 0.910 / 0.837 / 0.661 / 0.362 at cushion 3+ / 2.5 / 2 / 1.5 / 1 / below; Brier of ask, mid, `cp`, `q` and `min(q, mid)` at ask 0.85+ and 0.90+. Only `std` legs survive (the Protected rows carry no bid in that file).

## T2. Placed tickets (`research/loss_autopsy/legs_all.jsonl`)

```
jq -s -c 'def r4: ...; map(select(.sport == "nba" and (.result == "hit" or .result == "miss"))) | group_by(.combo) | map(. as $T | ($T | map(select(.stat == "reb"))) as $R | select(($R | length) > 0) | {combo: .[0].combo, date: .[0].slate_date, nreb: ($R | length), max_game: ($R | group_by(.event_id) | map(length) | max), max_team: ($R | group_by((.player_team // "x") + (.event_id // "")) | map(length) | max), same_player_reb2: ($R | group_by(.player_id) | map(select(length > 1)) | length), stacks: [$R[] | . as $r | $T[] | select(.player_id == $r.player_id and .player_id != null and .stat != "reb") | {a: $r.ticker, sa: $r.side, aa: $r.ask, ah: (if $r.result == "hit" then 1 else 0 end), b: .ticker, sb: .side, ba: .ask, bh: (if .result == "hit" then 1 else 0 end), bst: .stat}], reb_miss: ($R | map(select(.result == "miss")) | length)}) | {tickets: length, nreb_dist: (group_by(.nreb) | map([.[0].nreb, length])), max_game_dist: (group_by(.max_game) | map([.[0].max_game, length])), max_team_dist: (group_by(.max_team) | map([.[0].max_team, length])), tickets_same_player_reb2: (map(select(.same_player_reb2 > 0)) | length), tickets_with_stack: (map(select((.stacks | length) > 0)) | length), tickets_reb_miss: (group_by(.reb_miss) | map([.[0].reb_miss, length])), stack_pairs: (map(.stacks) | flatten | unique_by(.a + .sa + .b + .sb) | map(select(.aa != null and .ba != null)) | group_by(.sa + "_" + .sb) | map({sides: (.[0].sa + "_" + .[0].sb), n: length, a_ask: (map(.aa) | add / length | r4), a_hit: (map(.ah) | add / length | r4), b_ask: (map(.ba) | add / length | r4), b_hit: (map(.bh) | add / length | r4), both_hit: (map(.ah * .bh) | add / length | r4), ask_product: (map(.aa * .ba) | add / length | r4), r: ((map((.ah - .aa) * (.bh - .ba)) | add) / (map((.aa * (1 - .aa) * .ba * (1 - .ba)) | sqrt) | add) | r4)}))}' research/loss_autopsy/legs_all.jsonl > OUT/t2_ticket_structure.json
```

Only leg-level `result` is used; the ledger's ticket-level win flag counts cash-outs as wins.

## F1. Dec 26 forward day

`cat $R/CLA-228_scripts/hist228.jsonl $R/CLA-228_scripts/fwd_dec26.jsonl | jq -s -c`: window minutes per player = mean box minutes of the last 20 games with minutes above zero (all before Dec 26); `cushion = pmin * 65 / 36 * c20s / k`; legs with `m == true and ask != null` grouped by Protected flag and class, by class at ask 0.90+, and Protected legs by the 0.96 ask split (`OUT/f1_fwd_dec26_classes.json`).

## Right-tail table

Run on `$R/CLA-228_scripts/wf228.jsonl`, rows with `rg == "ceil"`, grouped by the reference ladder YES probability (under 0.03, 0.03-0.07, 0.07-0.12, 0.12-0.20, 0.20-0.35, 0.35+) with `c4(.y - .p; .sd)`; and the 0.07-0.35 band split by `hot >= 0.061` and by `cvp >= 0.15`. Output was printed, not saved; the values are in report section 3.7.

## Stages S1 and S2

See `README_stages.md` and the two `.jq` files. Inputs as run:

- S1: `cat $R/CLA-228_scripts/shadow_nba01_2026-12-27.jsonl data/prewarm_pool/pool_20261227T1157.json | jq -s -c '<s1 body>' > OUT/shadow_legrules_dec27_1157.jsonl`
- S2: `cat $R/CLA-228_scripts/shadow_nba01_2026-12-27.jsonl data/real_bets/2026-12-27_*.json | jq -s -c '<s2 body>' > OUT/d27_ticket_lint.json`

## Traps met

- `mean(f)` on an empty group divides null by zero and stops the whole program; guard on `length == 0`.
- Band class rates from the walk-forward panel are far too low for legs the market already prices at 0.85+ (mean class rate 0.847 against a 90.2% hit rate on 697 real legs). The class is a gate, never a probability.
- The cushion is not scale-free at rung 1: a 1+ rung with cushion 3 to 4 hits 94.7%, a 2+ rung 98.0%.
- `capture` on a ticker that does not match the pattern yields nothing, so the leg disappears from the stage output without an error. Compare row counts in and out (114 in, 114 out on the pool).
- A NO-side leg must be classed on the inverse cushion; the first lint draft gave NO legs the YES class.
- Every Dec 27 shadow row is `STALE_HISTORY` (no game files for Dec 22, 23 and 26), so the Dec 27 classes rest on features two to seven days old.
