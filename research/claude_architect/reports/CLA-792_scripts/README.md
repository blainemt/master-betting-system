# CLA-792 scripts: walk-forward follow-through on CLA-747 (pass 3)

All numbers in `../cla-792_walk_forward_validation_follow_through_on_report_cla_747_cro.md` come from the inline `jq` programs below (jq 1.7), run on 2026-12-28 between 11:15 and 11:30 AM PT with absolute paths. I opened no database. Every graded row is dated Dec 26, 2026 or earlier. Rows on tickers dated 26DEC27 or later are removed by ticker token, not by `date`. Python was not run: `cla792_shadow.py` is an **unexecuted** prototype.

Paths below are relative to `research/claude_architect/reports/`.

## Inputs (all reused, none rebuilt)

| File | Rows | Role |
|---|---:|---|
| `CLA-781_scripts/g781.jsonl` | 32,100 | Kalshi tracker legs Dec 3–26: last pre-tip ask `a1`, mid `m`, production `cp1`, outcome `y`, sport `s`, side, ticker `l` |
| `CLA-747_scripts/L_mlb.jsonl`, `L_nfl.jsonl`, `L_nhl.jsonl` | 69,524 / 97,972 / 38,841 | Ex-ante research rung legs `{sp,d,g,s,c,k,pm,pb,y}` (season `s`) |
| `../../loss_autopsy/legs_all.jsonl` | 12,418 (10,158 graded hit/miss before Dec 27) | Placed Kalshi ticket-legs Dec 1–26 |

## Outputs

| File | Rows | What |
|---|---:|---|
| `P1_mid.jsonl` | 12,742 | Kalshi test legs (6th date onward per cell, mid ≥ 0.85) with walk-forward class shift `dl`, `ntr`, placebo shift `dlp` |
| `P1_ask.jsonl` | 13,996 | Same, with the ask as the base forecast (ask ≥ 0.85) |
| `P2_ltt.jsonl` | 16,352 | Kalshi test legs (mid ≥ 0.80) with band-LTT floors `t85`, `t90` and reasons `r85`, `r90` ∈ cert / fail / thin |
| `P4_placed.jsonl` | 10,158 | Placed graded legs joined to the tracker mid (`m`) and LTT flags; PROT series stripped for the join |
| `P5_mlb.jsonl`, `P5_nfl.jsonl`, `P5_nhl.jsonl` | 26,216 / 12,824 / 28,129 | Season-forward test rungs (pm ≥ 0.85) with `pss` (n0 = 2000) and `ps` |
| `P5_mlb_placebo.jsonl` | 26,216 | MLB season-forward with `y` rotated across games within date × class × rung |

## P1: walk-forward class shift on the Kalshi mid (P1_ask: replace `mm: (.m | cl)` by `mm: (.a1 | cl)` and `m: .mm, a: .a1` by `m: .m, a: .mm`)

```
jq -s -c 'def lg: (. / (1 - .)) | log; def sg: 1 / (1 + ((0 - .) | exp)); def cl: if . < 0.005 then 0.005 elif . > 0.995 then 0.995 else . end; def fit($B; hk): ($B | to_entries | map(.value)) as $b | (($b | map(.n) | add) // 0) as $n | if $n < 50 then {dl: 0, n: $n} else {dl: (reduce range(8) as $_ (0; . as $dd | ($b | map(((.sx / .n + $dd) | sg) as $p | {g: (.n * $p - hk), H: (.n * $p * (1 - $p))})) as $G | $dd - (($G | map(.g) | add) / ($G | map(.H) | add)))), n: $n} end; map(select(.m != null and .a1 != null and .d < "2026-12-27")) | map(. + {c: (.s + "|" + (.l | split("-")[0]) + "|" + .side), mm: (.m | cl)}) | group_by(.c + .d + ((.mm * 20) | floor | tostring)) | map(sort_by(.l) | . as $G | [range(length)] | map($G[.] + {yp: $G[(. + 1) % ($G | length)].y})) | flatten | group_by(.c) | map(. as $C | ($C | map(.d) | unique) as $D | foreach $D[] as $d ({bins: {}, i: 0, out: []}; . as $st | ($C | map(select(.d == $d))) as $today | (if $st.i >= 5 then {r: fit($st.bins; .h), p: fit($st.bins; .hp)} else null end) as $f | .out = (if $f == null then [] else ($today | map(select(.mm >= 0.85)) | map({s, c, d, g, l, y, yp, m: .mm, a: .a1, cp: .cp1, dl: $f.r.dl, dlp: $f.p.dl, ntr: $f.r.n})) end) | .bins = reduce ($today[] | select(.mm >= 0.85)) as $r (.bins; (($r.mm * 200) | round | tostring) as $k | .[$k] = {sx: ((.[$k].sx // 0) + ($r.mm | lg)), n: ((.[$k].n // 0) + 1), h: ((.[$k].h // 0) + $r.y), hp: ((.[$k].hp // 0) + $r.yp)}) | .i += 1; .out[])) | flatten | .[]' CLA-781_scripts/g781.jsonl > CLA-792_scripts/P1_mid.jsonl
```

Scoring (paired Brier vs base, game-clustered z; `d` is in 1e-3):

```
jq -s -c 'def lg: (. / (1 - .)) | log; def sg: 1 / (1 + ((0 - .) | exp)); def S($R; f): ($R | length) as $N | (($R | map(f) | add) / $N) as $mu | ($R | group_by(.g) | map(((map(f) | add) - $mu * length) | . * .) | add) as $v | ($R | map(.g) | unique | length) as $G | {d: (($mu * 100000) | round / 100), z: (if $v > 0 then ((($mu / ((($G / ($G - 1)) * $v) | sqrt)) * $N) * 100 | round / 100) else null end)}; def gate($R; f): ($R | map(select((f) >= 0.90))) as $A | {n: ($A | length), hit: (if ($A | length) > 0 then (($A | map(.y) | add) / ($A | length) * 1000 | round / 10) else null end), cl: (if ($A | length) > 0 then (($A | map(f) | add) / ($A | length) * 1000 | round / 10) else null end)}; map(. + {x: .m}) | map(. + {pss: ((.x | lg) + .dl * .ntr / (.ntr + 2000) | sg), ps: ((.x | lg) + .dl | sg), ppl: ((.x | lg) + .dlp * .ntr / (.ntr + 2000) | sg)}) | map(. + {bx: ((.x - .y) * (.x - .y)), bs: ((.pss - .y) * (.pss - .y)), bu: ((.ps - .y) * (.ps - .y)), bp: ((.ppl - .yp) * (.ppl - .yp)), bxp: ((.x - .yp) * (.x - .yp))}) | ([group_by(.s)[] , group_by(.c)[]] | map(. as $R | {k: (if (($R | map(.c) | unique | length) == 1) then $R[0].c else $R[0].s end), n: length, G: (map(.g) | unique | length), hit: ((map(.y) | add) / length * 1000 | round / 10), x: ((map(.x) | add) / length * 1000 | round / 10), shr: S($R; .bs - .bx), uns: S($R; .bu - .bx), plc: S($R; .bp - .bxp), g_x: gate($R; .x), g_s: gate($R; .pss), g_u: gate($R; .ps)})) | .[]' CLA-792_scripts/P1_mid.jsonl
```

The ask version adds `bm: ((.m - .y) * (.m - .y))` and the contrasts `S($R; .bx - .bm)`, `S($R; .bs - .bm)`, `S($R; .bu - .bm)`, filtered to rows with `.m != null`.

## P2: walk-forward band-LTT on the Kalshi mid

```
jq -s -c 'def wlb($p; $n): 1.645 as $z | (($p + $z * $z / (2 * $n) - $z * ((($p * (1 - $p) / $n) + $z * $z / (4 * $n * $n)) | sqrt)) / (1 + $z * $z / $n)); def ltt($B; $T): reduce range(9; -1; -1) as $b ({tau: null, stop: false, any: false}; if .stop then . else ($B[$b | tostring]) as $c | if $c == null or (($c.gs | length) < 30) then . else (.any = true) | (if wlb($c.h / $c.n; ($c.gs | length)) >= $T then .tau = (0.80 + 0.02 * $b) else .stop = true end) end end) | {tau, r: (if .tau != null then "cert" elif .any then "fail" else "thin" end)}; def bi: (((. - 0.80) / 0.02) | floor) as $i | if $i > 9 then 9 else $i end; map(select(.m != null and .d < "2026-12-27" and .m >= 0.80)) | map(. + {c: (.s + "|" + (.l | split("-")[0]) + "|" + .side)}) | group_by(.c) | map(. as $C | ($C | map(.d) | unique) as $D | foreach $D[] as $d ({B: {}, i: 0, out: []}; . as $st | ($C | map(select(.d == $d))) as $today | .out = (if $st.i >= 5 then (ltt($st.B; 0.85)) as $L85 | (ltt($st.B; 0.90)) as $L90 | ($today | map({s, c, d, g, l, y, m, a: .a1, cp: .cp1, t85: $L85.tau, r85: $L85.r, t90: $L90.tau, r90: $L90.r})) else [] end) | .B = reduce $today[] as $r (.B; ($r.m | bi | tostring) as $k | .[$k].n += 1 | .[$k].h += $r.y | .[$k].gs[$r.g] = 1) | .i += 1; .out[])) | flatten | .[]' CLA-781_scripts/g781.jsonl > CLA-792_scripts/P2_ltt.jsonl
```

Summary: for each sport and T, the mid gate `m >= T` split into admit (cert and m ≥ τ, or thin), veto_cert (cert and m < τ) and fail. `zT = (hit − T) / sqrt(T(1−T)/n)`; `zM = Σ(y − m) / sqrt(Σ m(1−m))`.

## P4: placed legs joined to the tracker mid

```
cat CLA-781_scripts/g781.jsonl CLA-792_scripts/P2_ltt.jsonl ../../loss_autopsy/legs_all.jsonl | jq -n -c 'reduce inputs as $r ({M: {}, V: {}, P: []}; if ($r | has("combo")) then .P += [$r] elif ($r | has("r90")) then .V[$r.l] = {t85: $r.t85, r85: $r.r85, t90: $r.t90, r90: $r.r90} elif ($r | has("R_WIDE")) then .M[$r.l] = {m: $r.m, w: $r.w, a1: $r.a1, dm: $r.d} else . end) | . as $S | $S.P[] | select(.ticker != null and (.result == "hit" or .result == "miss")) | (.ticker | capture("-(?<t>[0-9]{2}[A-Z]{3}[0-9]{2})") | .t) as $tk | select(($tk | test("^26DEC")) and (($tk[5:7] | tonumber) < 27)) | ((.ticker | split("-")) as $p | ([($p[0] | sub("PROT"; ""))] + $p[1:] | join("-")) + ":" + .side) as $key | ($S.M[$key]) as $mm | ($S.V[$key]) as $vv | (.market // "") as $mk | {combo, tag, date, sport, ticker, side, mk: $mk, player, ask, cp: .cal_p, mp: .model_p, y: (if .result == "hit" then 1 else 0 end), tw: .ticket_won, tn: .ticket_n_legs, lead_h, m: ($mm.m // null), w: ($mm.w // null), t85: ($vv.t85 // null), r85: ($vv.r85 // null), t90: ($vv.t90 // null), r90: ($vv.r90 // null)}' > CLA-792_scripts/P4_placed.jsonl
```

The `cls` field written into `P4_placed.jsonl` is wrong for game lines because `player` is filled on them. Every summary therefore reclassifies with this function:

```
def c2: if (.mk | test("PROT")) then (if .side == "yes" then "PROT_YES" else "PROT_NO" end) elif (.mk | test("TOTAL|SPREAD|GAME|ML")) then "GAMELINE_" + (.side | ascii_upcase) elif .side == "no" then "PLAYER_NO" else "PLAYER_YES_UNPROT" end;
```

368 graded legs with a null ask are dropped from every placed-leg table.

## P5: season-forward class shift on research rungs (MLB shown; NFL adds `.s >= 2016` and tests `[2022..2026]`)

```
jq -s -c 'def lg: (. / (1 - .)) | log; def sg: 1 / (1 + ((0 - .) | exp)); def cl: if . < 0.005 then 0.005 elif . > 0.995 then 0.995 else . end; map(select(.pm >= 0.85) | . + {x: (.pm | cl | lg)}) | . as $A | ($A | map(.s) | unique) as $S | [$S[] as $t | ($A | map(.c) | unique)[] as $c | ($A | map(select(.c == $c))) as $C | ($C | map(select(.s < $t))) as $tr | ($C | map(select(.s == $t))) as $te | select(($tr | length) >= 500 and ($te | length) > 0) | ($tr | length) as $n | (reduce range(8) as $_ (0; . as $dd | ($tr | map((.x + $dd) | sg) ) as $P | $dd - (([range($n)] | map($P[.] - $tr[.].y) | add) / ($P | map(. * (1 - .)) | add)))) as $dl | $te[] | {sp, t: $t, c, g, y, pm, pss: ((.x + $dl * $n / ($n + 2000)) | sg), ps: ((.x + $dl) | sg), dl: $dl, ntr: $n}] | .[]' CLA-747_scripts/L_mlb.jsonl > CLA-792_scripts/P5_mlb.jsonl
```

Placebo: insert `group_by(.d + .c + (.k | tostring)) | map(sort_by(.g) | . as $G | [range(length)] | map($G[.] + {y: $G[(. + 1) % ($G | length)].y, y0: $G[.].y})) | flatten |` after the first `map`.

## Golden values

| Check | Value |
|---|---|
| P1 NBA mid ≥ 0.85 test legs, games, Δ shrunk (z) | 5,728; 99; −0.00e-3 (−0.02) |
| P1 NBA ask-shift vs mid | +2.39e-3 (z 2.91) |
| P2 all sports T 0.90 veto_cert | 1,360 legs, hit 92.8%, zT +3.43 |
| P4 NBA PROT YES ask ≥ 0.90: mid ≥ 0.90 / mid < 0.90 | 571 at 90.4% / 417 at 82.5% |
| P5 MLB pooled Δ shrunk | −0.54e-3 (z −8.19) over 26,216 legs, 3,993 games |
| P5 NHL TA k9 Δ shrunk | −0.30e-3 (z −3.26), 3,223 games |
