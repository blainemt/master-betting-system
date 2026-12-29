# CLA-703 scripts (booster count v2.2 shadow prototype)

Run 2026-12-28, worker 5, from about 07:38 PT. Research only: no bets, no RFQs, no production edits, no SQLite database opened.

**What ran and what did not.** Every jq program below was executed inline with `jq` (one-line programs; `python3` needed approval in this runner and was not used). `cla703_booster_count_v22.py` and `test_cla703_v22.py` are **NOT EXECUTED**: they are a port of the jq stages, and the tests assert that the port reproduces the jq outputs saved here.

`S` = `/workspace/master-betting/research/claude_architect/reports`. Every input ends before Dec 27 (tracker slates Dec 3 to Dec 26). The replay uses the Dec 26 slate only.

## Files

| File | What it is | How produced |
|---|---|---|
| `c703.jsonl` | 27,844 graded tracker legs (CLA-669 `q669`) plus walk-forward cell features `ck`, `hn`, `hz`, `cy`, `cm` | Stage C v2 |
| `t703.jsonl` | Per group × date × K tickets under four policies S, L, M1, M2 (K = 99 is the full sorted pool) | Stage A |
| `b703_fixedK.tsv` | Fixed-K walk-forward haircut and policy comparison | B1 |
| `b703_budget_wf.tsv` | Budget-rule walk-forward with haircut-sized count | B2 |
| `e703_eligible.tsv` | Count replay restricted to rule-eligible leg classes | B5 |
| `d703_dabble.tsv` | Dabble-length replay with targeted requote policies | B7 |
| `stage_f_leg_features.jq` | Prototype stage F: leg features and decision | written, run on fixtures and replay |
| `stage_t_ticket_count.jq` | Prototype stage T: Kalshi ticket count | run on ticket fixtures |
| `stage_d_dabble16.jq` | Prototype stage D: exactly-16 Dabble slip | run on Dabble fixtures and replay |
| `fixtures_legs.jsonl` | 32 hand-built leg rows, one per branch (`fx` id) | hand-written |
| `expected_leg_features.jsonl` | Stage F on the leg fixtures | P-F |
| `fixtures_tickets.json` | 4 ticket fixtures (raw legs) | hand-written |
| `expected_tickets.jsonl` | Stage F then stage T on the ticket fixtures | P-T |
| `fixtures_dabble.json` | 2 Dabble fixtures (18 events + duplicate + soccer; 15 events) | P-DG generator |
| `expected_dabble.jsonl` | Stage F then stage D on the Dabble fixtures | P-D |
| `replay_dec26_leg_features.jsonl` | Stage F on the 1,206 Dec 26 tracker legs (venue dabble, replay) | P-R1 |
| `replay_dec26_dabble16.json` | Stage D on that slate | P-R2 |
| `replay_dec26_summary.json` | Decision counts by class, tags, slip outcome | P-R3 |
| `cla703_booster_count_v22.py` | stdlib Python port of F, T, D plus `shadow_rows()` and a CLI | NOT EXECUTED |
| `test_cla703_v22.py` | unittest: port vs expected jq outputs, tolerance 1e-9 | NOT EXECUTED |
| `ledger_entry_cla703.json` | Multiple-testing ledger entry | hand-written |

To run the Python where it is allowed:
`python3 -m unittest research/claude_architect/reports/CLA-703_scripts/test_cla703_v22.py`

---

## Analysis programs (main thread, verbatim)

### Stage C v2: walk-forward cells → `c703.jsonl`

`jq -s -c '<C>' S/CLA-669_scripts/q669.jsonl > S/CLA-703_scripts/c703.jsonl`

```
def bnd: if .pF >= 0.95 then "a" elif .pF >= 0.90 then "b" else "c" end; def lb: if 600 > .ldF then "s" elif 1500 > .ldF then "m" else "l" end; def fm: if (.se|test("SPREAD|TOTAL|GAME")) then "line" else "prop" end; def ck: .sp + "|" + fm + "|" + .sd + "|" + bnd + "|" + lb; def inb: .pF >= 0.85 and 0.97 >= .pF and 5 >= .wF; group_by(.d) | reduce .[] as $D ({acc: {}, out: []}; .acc as $a | .out += [$D[] | if inb then (ck) as $k | ($a[$k] // {n:0,dn:0,sy:0,sm:0}) as $c | . + {ck: $k, hn: $c.n, hz: (if $c.n >= 30 then ($c.dn/$c.n) else null end), cy: ($c.sy/($c.n+50)), cm: ($c.sm/($c.n+50))} else . + {ck: null} end] | reduce ($D[] | select(inb)) as $x (.; .acc[$x|ck] = ((.acc[$x|ck] // {n:0,dn:0,sy:0,sm:0}) | .n += 1 | .dn += (if (0 - 0.02) >= ($x.pL - $x.pF) then 1 else 0 end) | .sy += ($x.y - $x.pF) | .sm += ($x.pL - $x.pF)))) | .out[]
```

(Stage C v1, superseded, used the cell `sp|se|sd|bnd|lb|wb` with width bucket `wb`; only 1,278 legs reached 30 prior cell rows, so it was coarsened.)

Fields: `hz` prior-date DN2 rate in the cell (null below 30 prior legs), `cy` prior Σ(y − pF)/(n + 50), `cm` prior Σ(pL − pF)/(n + 50), `hn` prior cell count. Only legs in band and tight at F (0.85–0.97, width ≤ 5c) enter the cells; cells use strictly earlier dates.

### C-check: does the hazard or offset predict anything

```
def r3: (. * 1000 | round) / 1000; map(select(.ck != null)) | (["inb", length, "hz_ok", (map(select(.hz != null))|length), "cells", (map(.ck)|unique|length)] | @tsv), (map(select(.hz != null)) | map(. + {hb: (if .hz >= 0.15 then "c_hi15" elif .hz >= 0.07 then "b_mid" else "a_lo7" end), dn: (if (0 - 0.02) >= (.pL - .pF) then 1 else 0 end)}) | group_by(.hb)[] | length as $n | ["HZ", .[0].hb, $n, (map(.hz)|add/$n|r3), "realDN2", (map(.dn)|add/$n|r3), "y_minus_pF", (map(.y - .pF)|add/$n|r3), "y_minus_pL", (map(.y - .pL)|add/$n|r3), "pF", (map(.pF)|add/$n|r3)] | @tsv), (map(select(.hn >= 30)) | map(. + {cb: (if .cy >= 0.01 then "c_pos" elif (0 - 0.01) >= .cy then "a_neg" else "b_flat" end)}) | group_by(.cb)[] | length as $n | ["CY", .[0].cb, $n, (map(.cy)|add/$n|r3), "y_minus_pF", (map(.y - .pF)|add/$n|r3), "y_minus_pL", (map(.y - .pL)|add/$n|r3)] | @tsv)
```

### Stage A: tickets under S, L, M1, M2 → `t703.jsonl`

`jq -s -c '<A>' S/CLA-703_scripts/c703.jsonl > S/CLA-703_scripts/t703.jsonl`

```
def best($pf; $wf; $pol): map(select(.[$pf] >= 0.85 and 0.97 >= .[$pf] and 5 >= .[$wf])) | (if $pol == "M1" then map(select((.hz // 0) < 0.10)) else . end) | map(. + {q: (if $pol == "M2" then (.pF + (.cy // 0)) else .[$pf] end)}) | if length == 0 then null else (max_by(.q) | {p: .q, pF, pL, y, l, sp, sd, se, hz, cy}) end; def tk($G; $pf; $wf; $pol; $K): [$G[] | best($pf; $wf; $pol)] | map(select(. != null)) | sort_by(0 - .p) | .[0:$K]; . as $A | ("nba","nhl","ncaab","core") as $grp | ($A|map(select(($grp == "core" and .sp != "ncaab") or (.sp == $grp)))) | group_by(.d)[] | .[0].d as $d | group_by(.g) as $G | (3,5,8,12,16,99) as $K | {grp: $grp, d: $d, K: $K, S: tk($G; "pF"; "wF"; "S"; $K), L: tk($G; "pL"; "wL"; "L"; $K), M1: tk($G; "pF"; "wF"; "M1"; $K), M2: tk($G; "pF"; "wF"; "M2"; $K)} | select($K == 99 or ([.S, .L, .M1, .M2] | map(length) | min) == $K)
```

S = first quote, L = last pre-tip quote, M1 = S minus legs with prior hazard ≥ 0.10, M2 = rank and price at pF + cy.

### B1: fixed-K walk-forward haircut → `b703_fixedK.tsv`

```
def r3: (. * 1000 | round) / 1000; def pr($T; $h): $T | map([(.p + $h), 0.995] | min) | reduce .[] as $x (1; . * $x); def cl($T): if ($T|map(.y)|min) == 1 then 1 else 0 end; def mi($T): $T|map(1 - .y)|add; def mse($x): ($x|length) as $n | ($x|add/$n) as $m | [($m|r3), (if $n > 1 then (((($x|map((. - $m)*(. - $m))|add)/($n*($n - 1)))|sqrt)|r3) else null end)]; map(select(.K != 99)) | group_by(.grp + "|" + (.K|tostring))[] | sort_by(.d) | . as $R | [range(0; length) as $i | $R[$i] as $t | ($R[0:$i] | map(.S[])) as $P | select(($i >= 4) and ($P|length) > 0) | ($P|map(.y - .p)|add/($P|length)) as $hy | ($P|map(.pL - .pF)|add/($P|length)) as $hm | {grp: $t.grp, K: $t.K, d: $t.d, hy: $hy, hm: $hm, cS: cl($t.S), cL: cl($t.L), c1: cl($t.M1), c2: cl($t.M2), mS: mi($t.S), mL: mi($t.L), m1: mi($t.M1), m2: mi($t.M2), PS: pr($t.S; 0), PHy: pr($t.S; $hy), PHm: pr($t.S; $hm), PL: pr($t.L; 0), P1: pr($t.M1; 0), P2: pr($t.M2; 0)}] | select(length >= 5) | . as $W | [$W[0].grp, $W[0].K, length, "hy", ($W|map(.hy)|add/length|r3), "cS_cL_c1_c2", ($W|map(.cS)|add/length|r3), ($W|map(.cL)|add/length|r3), ($W|map(.c1)|add/length|r3), ($W|map(.c2)|add/length|r3), "dM1", mse($W|map(.m1 - .mS))[], "dM2", mse($W|map(.m2 - .mS))[], "dL", mse($W|map(.mL - .mS))[], "calS", mse($W|map(.cS - .PS))[], "calSHy", mse($W|map(.cS - .PHy))[], "calSHm", mse($W|map(.cS - .PHm))[], "calL", mse($W|map(.cL - .PL))[], "BrS", ($W|map((.cS - .PS)*(.cS - .PS))|add/length|r3), "BrSHy", ($W|map((.cS - .PHy)*(.cS - .PHy))|add/length|r3), "BrL", ($W|map((.cL - .PL)*(.cL - .PL))|add/length|r3)] | @tsv
```

### B2: budget walk-forward with haircut-sized count → `b703_budget_wf.tsv`

```
def r3: (. * 1000 | round) / 1000; def bud($T; $h; $tgt): reduce ($T[] | . + {pp: ([.p + $h, 0.995] | min)}) as $x ({pr: 1, L: []}; if (.pr * $x.pp) >= $tgt then .pr = .pr * $x.pp | .L += [$x] else . end) | {n: (.L|length), pc: .pr, cl: (if (.L|length) > 0 and (.L|map(.y)|min) == 1 then 1 else 0 end), mi: (.L|map(1 - .y)|add // 0), pmi: (.L|map(1 - .pp)|add // 0)}; def mse($x): ($x|length) as $n | ($x|add/$n) as $m | [($m|r3), (if $n > 1 then (((($x|map((. - $m)*(. - $m))|add)/($n*($n - 1)))|sqrt)|r3) else null end)]; map(select(.K == 99)) | group_by(.grp)[] | sort_by(.d) | . as $R | (0.75, 0.60) as $tgt | [range(0; length) as $i | $R[$i] as $t | ($R[0:$i] | map(.S[0:8][])) as $P | select($i >= 3) | ([($P|map(.y - .p)|add/($P|length)), 0] | min) as $h | {h: $h, S: bud($t.S; 0; $tgt), SH: bud($t.S; $h; $tgt), L: bud($t.L; 0; $tgt), M2: bud($t.M2; 0; $tgt)}] as $W | [$R[0].grp, $tgt, ($W|length), "h", ($W|map(.h)|add/length|r3), "legs_S_SH_L", ($W|map(.S.n)|add/length|r3), ($W|map(.SH.n)|add/length|r3), ($W|map(.L.n)|add/length|r3), "clean_S_SH_L_M2", ($W|map(.S.cl)|add/length|r3), ($W|map(.SH.cl)|add/length|r3), ($W|map(.L.cl)|add/length|r3), ($W|map(.M2.cl)|add/length|r3), "calS", mse($W|map(.S.cl - .S.pc))[], "calSH", mse($W|map(.SH.cl - .SH.pc))[], "calL", mse($W|map(.L.cl - .L.pc))[], "calM2", mse($W|map(.M2.cl - .M2.pc))[], "SH_minus_S_clean", mse($W|map(.SH.cl - .S.cl))[], "L_minus_S", mse($W|map(.L.cl - .S.cl))[], "missS_SH_L", ($W|map(.S.mi)|add/length|r3), ($W|map(.SH.mi)|add/length|r3), ($W|map(.L.mi)|add/length|r3), "BrS_SH_L", ($W|map((.S.cl - .S.pc)*(.S.cl - .S.pc))|add/length|r3), ($W|map((.SH.cl - .SH.pc)*(.SH.cl - .SH.pc))|add/length|r3), ($W|map((.L.cl - .L.pc)*(.L.cl - .L.pc))|add/length|r3)] | @tsv
```

### B3: DEC (bias decomposition) and DISP (display haircut on the same stale ticket), printed

The first attempt failed (`dec($L)` ran `group_by` on the caller); this is the version that ran.

```
def r3: (. * 1000 | round) / 1000; def r4: (. * 10000 | round) / 10000; def bud($T; $tgt): reduce $T[] as $x ({pr: 1, L: []}; if (.pr * $x.p) >= $tgt then .pr = .pr * $x.p | .L += [$x] else . end) | .L; def pr($T; $h): $T | map([(.p + $h), 0.995] | min) | reduce .[] as $x (1; . * $x); def cl($T): if ($T|length) > 0 and ($T|map(.y)|min) == 1 then 1 else 0 end; def mse($x): ($x|length) as $n | ($x|add/$n) as $m | [($m|r3), (if $n > 1 then (((($x|map((. - $m)*(. - $m))|add)/($n*($n - 1)))|sqrt)|r3) else null end)]; def dec: length as $n | (map(.y - .pF)|add/$n) as $m | [$n, "y-pF", ($m|r4), "pL-pF", (map(.pL - .pF)|add/$n|r4), "y-pL", (map(.y - .pL)|add/$n|r4), "se_date", (((group_by(.d)|map(map(.y - .pF - $m)|add|. * .)|add)|sqrt)/$n|r4)]; map(select(.K == 99)) | group_by(.grp)[] | sort_by(.d) | . as $R | $R[0].grp as $g | (["DEC", $g, "top8S"] + ($R|map(.d as $d | .S[0:8][] | . + {d: $d})|dec) | @tsv), (["DEC", $g, "allS"] + ($R|map(.d as $d | .S[] | . + {d: $d})|dec) | @tsv), ((0.75, 0.60) as $tgt | [range(3; ($R|length)) as $i | $R[$i] as $t | ($R[0:$i] | map(.S[0:8][])) as $P | ([($P|map(.y - .p)|add/($P|length)), 0] | min) as $h | ([($P|map(.pL - .pF)|add/($P|length)), 0] | min) as $hm | bud($t.S; $tgt) as $B | {c: cl($B), p0: pr($B; 0), ph: pr($B; $h), ph2: pr($B; $h/2), phm: pr($B; $hm)}] as $W | ["DISP", $g, $tgt, ($W|length), "cal_raw", mse($W|map(.c - .p0))[], "cal_h", mse($W|map(.c - .ph))[], "cal_h2", mse($W|map(.c - .ph2))[], "cal_hm", mse($W|map(.c - .phm))[], "Br_raw_h_h2_hm", ($W|map((.c - .p0)*(.c - .p0))|add/length|r3), ($W|map((.c - .ph)*(.c - .ph))|add/length|r3), ($W|map((.c - .ph2)*(.c - .ph2))|add/length|r3), ($W|map((.c - .phm)*(.c - .phm))|add/length|r3)] | @tsv)
```

### B4: static-quote flag at the last mid (printed, on `c703.jsonl`)

```
def r4: (. * 10000 | round) / 10000; def st: length as $n | if $n == 0 then [0] else (map(.y - .pL)|add/$n) as $m | (group_by(.g) | map(map(.y - .pL - $m)|add)) as $c | [$n, ($c|length), (map(.pL)|add/$n|r4), (map(.y)|add/$n|r4), ($m|r4), ((($c|map(. * .)|add)|sqrt)/$n|r4)] end; map(select(.pL >= 0.85 and 0.97 >= .pL and 5 >= .wL)) | map(. + {h: (if .d >= "2026-12-14" then "H2" else "H1" end), stc: (if .pF == .pL and .pE == .pL then "static" else "moved" end)}) | (group_by(.sp + .stc)[] | (["ST", .[0].sp, .[0].stc] + st | @tsv), (group_by(.h)[] | (["STH", .[0].sp, .[0].stc, .[0].h] + st) | @tsv)), (map(select(.sp != "ncaab" and .pL >= 0.93)) | group_by(.sp + .stc)[] | (["ST93", .[0].sp, .[0].stc] + st | @tsv))
```

### B4b: stale-selected shortfall breakdown (printed, on `t703.jsonl`)

```
def r4: (. * 10000 | round) / 10000; def dec: length as $n | (map(.y - .pF)|add/$n) as $m | [$n, "y-pF", ($m|r4), "pF", (map(.pF)|add/$n|r4), "pL-pF", (map(.pL - .pF)|add/$n|r4), "y-pL", (map(.y - .pL)|add/$n|r4), "se_date", (((group_by(.d)|map(map(.y - .pF - $m)|add|. * .)|add)|sqrt)/$n|r4)]; map(select(.K == 99 and .grp == "core")) as $R | (["L_top8"] + ($R|map(.d as $d | .L[0:8][] | . + {d: $d})|dec) | @tsv), (["S_top8_not_inL8"] + ($R|map(.d as $d | (.L[0:8]|map(.l)) as $ll | .S[0:8][] | select(. as $x | ($ll|index($x.l)) == null) | . + {d: $d})|dec) | @tsv), (["S_top8_also_inL8"] + ($R|map(.d as $d | (.L[0:8]|map(.l)) as $ll | .S[0:8][] | select(. as $x | ($ll|index($x.l)) != null) | . + {d: $d})|dec) | @tsv), ($R|map(.d as $d | .S[0:8][] | . + {d: $d}) | group_by(.se + "|" + .sd)[] | (["S8cls", .[0].se, .[0].sd] + dec) | @tsv), ($R|map(.d as $d | .S[0:8][] | . + {d: $d}) | map(. + {r: (if .pF >= 0.95 then "95+" elif .pF >= 0.92 then "92-95" else "lt92" end)}) | group_by(.r)[] | (["S8band", .[0].r] + dec) | @tsv)
```

### B5: replay on rule-eligible classes → `e703_eligible.tsv` (on `c703.jsonl`)

```
def r3: (. * 1000 | round) / 1000; def isl: (.se|test("SPREAD|TOTAL|GAME")); def el($e): if $e == "E1_protproxy" then (.sp != "ncaab" and (isl|not) and .sd == "yes") elif $e == "E2_core_yes" then (.sp != "ncaab" and (isl|not) and .sd == "yes") elif $e == "E3_ncaab_lines" then (.sp == "ncaab") elif $e == "E4_core_player_no" then (.sp != "ncaab" and (isl|not) and .sd == "no") else true end; def lo($e): if $e == "E1_protproxy" then 0.96 else 0.85 end; def hi($e): if $e == "E1_protproxy" then 0.99 else 0.97 end; def best($pf; $wf; $e): map(select(.[$pf] >= lo($e) and hi($e) >= .[$pf] and 5 >= .[$wf])) | if length == 0 then null else (max_by(.[$pf]) | {p: .[$pf], y, pL, pF}) end; def tk($G; $pf; $wf; $e): [$G[] | best($pf; $wf; $e)] | map(select(. != null)) | sort_by(0 - .p); def bud($T; $tgt): reduce $T[] as $x ({pr: 1, L: []}; if (.pr * $x.p) >= $tgt then .pr = .pr * $x.p | .L += [$x] else . end) | {n: (.L|length), pc: .pr, cl: (if (.L|length) > 0 and (.L|map(.y)|min) == 1 then 1 else 0 end), mi: (.L|map(1 - .y)|add // 0)}; def fk($T; $K): $T[0:$K] | {n: length, mi: (map(1 - .y)|add // 0), pm: (map(1 - .p)|add // 0)}; def mse($x): ($x|length) as $n | ($x|add/$n) as $m | [($m|r3), (if $n > 1 then (((($x|map((. - $m)*(. - $m))|add)/($n*($n - 1)))|sqrt)|r3) else null end)]; . as $A | ("E1_protproxy","E2_core_yes","E3_ncaab_lines","E4_core_player_no") as $e | ($A|map(select(el($e)))) | [group_by(.d)[] | group_by(.g) as $G | {S: tk($G; "pF"; "wF"; $e), L: tk($G; "pL"; "wL"; $e)}] as $D | ((3,5,8) as $K | ($D|map(select((.S|length) >= $K and (.L|length) >= $K)) | map({s: fk(.S; $K), l: fk(.L; $K)})) as $W | select(($W|length) >= 5) | ["FK", $e, $K, ($W|length), "S_miss_pred", ($W|map(.s.mi)|add/length|r3), ($W|map(.s.pm)|add/length|r3), "L_miss_pred", ($W|map(.l.mi)|add/length|r3), ($W|map(.l.pm)|add/length|r3), "dL", mse($W|map(.l.mi - .s.mi))[]] | @tsv), ((0.75, 0.60) as $tgt | ($D|map(select((.S|length) > 0 and (.L|length) > 0)) | map({s: bud(.S; $tgt), l: bud(.L; $tgt)})) as $W | ["BUD", $e, $tgt, ($W|length), "legs_S_L", ($W|map(.s.n)|add/length|r3), ($W|map(.l.n)|add/length|r3), "calS", mse($W|map(.s.cl - .s.pc))[], "calL", mse($W|map(.l.cl - .l.pc))[], "L_minus_S_clean", mse($W|map(.l.cl - .s.cl))[]] | @tsv)
```

E1 (YES props at 0.96–0.99, the *PROT proxy: CLA-303 found the PROT mid equals the standard mid) and E2 share a filter and differ only in band. The panel holds no `*PROT` series, so E1/E2 are proxies.

### B6: selection haircut by class and half (printed, on `c703.jsonl`)

```
def r4: (. * 10000 | round) / 10000; def isl: (.se|test("SPREAD|TOTAL|GAME")); def cls: if .sp == "ncaab" then "ncaab_line" elif .sd == "no" then "core_player_no" else "core_yes_prop" end; def best($pf; $wf): map(select(.[$pf] >= 0.85 and 0.97 >= .[$pf] and 5 >= .[$wf])) | if length == 0 then null else (max_by(.[$pf]) | {p: .[$pf], y, pL, pF, c: cls, d}) end; def dec($k): length as $n | if $n == 0 then [0] else (map(.y - .[$k])|add/$n) as $m | [$n, ($m|r4), (((group_by(.d)|map(map(.y - .[$k] - $m)|add|. * .)|add)|sqrt)/$n|r4)] end; . as $A | ("core_player_no","core_yes_prop","ncaab_line") as $c | ($A|map(select(cls == $c))) | [group_by(.d)[] | group_by(.g) as $G | {S: ([$G[] | best("pF"; "wF")] | map(select(. != null)) | sort_by(0 - .p) | .[0:8]), L: ([$G[] | best("pL"; "wL")] | map(select(. != null)) | sort_by(0 - .p) | .[0:8])}] as $D | ($D|map(.S[])) as $S | ($D|map(.L[])) as $L | ["SEL", $c, "S_y-pF", ($S|dec("pF"))[], "H1", ($S|map(select("2026-12-14" > .d))|dec("pF"))[], "H2", ($S|map(select(.d >= "2026-12-14"))|dec("pF"))[], "L_y-pL", ($L|dec("pL"))[], "H1", ($L|map(select("2026-12-14" > .d))|dec("pL"))[], "H2", ($L|map(select(.d >= "2026-12-14"))|dec("pL"))[]] | @tsv
```

### B7: Dabble-length targeted requote → `d703_dabble.tsv` (on `c703.jsonl`)

Policies: S first quote; L last quote; H requote player NO legs only; X exclude player NO.

```
def r3: (. * 1000 | round) / 1000; def pno: (.sp != "ncaab" and .sd == "no"); def pp($pol): if $pol == "L" then {p: .pL, w: .wL} elif $pol == "H" and pno then {p: .pL, w: .wL} else {p: .pF, w: .wF} end; def best($pol): map(. + pp($pol)) | map(select(.p >= 0.85 and 0.97 >= .p and 5 >= .w and ($pol != "X" or (pno|not)))) | if length == 0 then null else (max_by(.p) | {p, y}) end; def tk($G; $pol; $K): [$G[] | best($pol)] | map(select(. != null)) | sort_by(0 - .p) | .[0:$K]; def sc($T): {mi: ($T|map(1 - .y)|add), pm: ($T|map(1 - .p)|add), cl: (if ($T|map(.y)|min) == 1 then 1 else 0 end)}; def mse($x): ($x|length) as $n | ($x|add/$n) as $m | [($m|r3), (if $n > 1 then (((($x|map((. - $m)*(. - $m))|add)/($n*($n - 1)))|sqrt)|r3) else null end)]; [group_by(.d)[] | .[0].d as $d | group_by(.g) as $G | (8,12,16) as $K | [tk($G; "S"; $K), tk($G; "L"; $K), tk($G; "H"; $K), tk($G; "X"; $K)] as $T | select(($T|map(length)|min) == $K) | {K: $K, d: $d, r: ($T|map(sc(.)))}] | group_by(.K)[] | . as $W | ["DAB", $W[0].K, length, "miss_S_L_H_X", ($W|map(.r[0].mi)|add/length|r3), ($W|map(.r[1].mi)|add/length|r3), ($W|map(.r[2].mi)|add/length|r3), ($W|map(.r[3].mi)|add/length|r3), "pred_S_L_H_X", ($W|map(.r[0].pm)|add/length|r3), ($W|map(.r[1].pm)|add/length|r3), ($W|map(.r[2].pm)|add/length|r3), ($W|map(.r[3].pm)|add/length|r3), "dL", mse($W|map(.r[1].mi - .r[0].mi))[], "dH", mse($W|map(.r[2].mi - .r[0].mi))[], "dX", mse($W|map(.r[3].mi - .r[0].mi))[], "dH_minus_L", mse($W|map(.r[2].mi - .r[1].mi))[], "H1_dL", mse($W|map(select("2026-12-14" > .d))|map(.r[1].mi - .r[0].mi))[], "H2_dL", mse($W|map(select(.d >= "2026-12-14"))|map(.r[1].mi - .r[0].mi))[]] | @tsv
```

### B8: budget calibration by chronological half (printed, on `c703.jsonl`)

```
def r3: (. * 1000 | round) / 1000; def isl: (.se|test("SPREAD|TOTAL|GAME")); def el($e): if $e == "core_yes" then (.sp != "ncaab" and .sd == "yes") elif $e == "core_pno" then (.sp != "ncaab" and .sd == "no") else (.sp != "ncaab") end; def best($pf; $wf): map(select(.[$pf] >= 0.85 and 0.97 >= .[$pf] and 5 >= .[$wf])) | if length == 0 then null else (max_by(.[$pf]) | {p: .[$pf], y}) end; def tk($G; $pf; $wf): [$G[] | best($pf; $wf)] | map(select(. != null)) | sort_by(0 - .p); def bud($T; $tgt): reduce $T[] as $x ({pr: 1, L: []}; if (.pr * $x.p) >= $tgt then .pr = .pr * $x.p | .L += [$x] else . end) | {n: (.L|length), pc: .pr, cl: (if (.L|length) > 0 and (.L|map(.y)|min) == 1 then 1 else 0 end)}; def mse($x): ($x|length) as $n | if $n == 0 then [null, null] else ($x|add/$n) as $m | [($m|r3), (if $n > 1 then (((($x|map((. - $m)*(. - $m))|add)/($n*($n - 1)))|sqrt)|r3) else null end)] end; . as $A | ("core","core_pno","core_yes") as $e | ($A|map(select(el($e)))) | [group_by(.d)[] | .[0].d as $d | group_by(.g) as $G | {d: $d, S: tk($G; "pF"; "wF"), L: tk($G; "pL"; "wL")} | select((.S|length) > 0 and (.L|length) > 0)] as $D | (0.75, 0.60) as $tgt | ($D|map({h: (if .d >= "2026-12-14" then "H2" else "H1" end), s: bud(.S; $tgt), l: bud(.L; $tgt)})) as $W | ["BUDH", $e, $tgt, "H1n", ($W|map(select(.h == "H1"))|length), "calS", mse($W|map(select(.h == "H1"))|map(.s.cl - .s.pc))[], "calL", mse($W|map(select(.h == "H1"))|map(.l.cl - .l.pc))[], "H2n", ($W|map(select(.h == "H2"))|length), "calS", mse($W|map(select(.h == "H2"))|map(.s.cl - .s.pc))[], "calL", mse($W|map(select(.h == "H2"))|map(.l.cl - .l.pc))[]] | @tsv
```

---

## Analysis programs added after the fork launched (main thread, verbatim)

### B9: hazard buckets with game-clustered SE (printed, on `c703.jsonl`; report §3.5)

```
def r4: (. * 10000 | round) / 10000; def st($k): length as $n | (map(.y - .[$k])|add/$n) as $m | [$n, ($m|r4), (((group_by(.g)|map(map(.y - .[$k] - $m)|add|. * .)|add)|sqrt)/$n|r4)]; map(select(.hz != null)) | map(. + {hb: (if .hz >= 0.15 then "c_hi15" elif .hz >= 0.07 then "b_mid" else "a_lo7" end), dn: (if (0 - 0.02) >= (.pL - .pF) then 1 else 0 end)}) | (group_by(.hb)[] | ["HZ", .[0].hb, "dn2", (map(.dn)|add/length|r4), "y-pF"] + st("pF") + ["y-pL"] + st("pL") | @tsv), (map(select(.sp != "ncaab")) | group_by(.hb)[] | ["HZcore", .[0].hb, "dn2", (map(.dn)|add/length|r4), "y-pF"] + st("pF") | @tsv)
```

### B10: hit rate and Brier of the selected top-8 legs by class (printed, on `c703.jsonl`; report §3.3)

```
def r4: (. * 10000 | round) / 10000; def cls: if .sp == "ncaab" then "ncaab_line" elif .sd == "no" then "core_player_no" else "core_yes_prop" end; def best($pf; $wf): map(select(.[$pf] >= 0.85 and 0.97 >= .[$pf] and 5 >= .[$wf])) | if length == 0 then null else (max_by(.[$pf]) | {p: .[$pf], y, pL, pF, d}) end; def br($k): length as $n | (map((.[$k] - .y)*(.[$k] - .y))|add/$n|r4); . as $A | ("core_player_no","core_yes_prop","ncaab_line") as $c | ($A|map(select(cls == $c))) | [group_by(.d)[] | group_by(.g) as $G | {S: ([$G[] | best("pF"; "wF")] | map(select(. != null)) | sort_by(0 - .p) | .[0:8]), L: ([$G[] | best("pL"; "wL")] | map(select(. != null)) | sort_by(0 - .p) | .[0:8])}] as $D | ($D|map(.S[])) as $S | ($D|map(.L[])) as $L | ["BRIER", $c, "S_n", ($S|length), "hit", ($S|map(.y)|add/length|r4), "pF", ($S|map(.pF)|add/length|r4), "BrF", ($S|br("pF")), "BrL_sameLegs", ($S|br("pL")), "L_n", ($L|length), "hit", ($L|map(.y)|add/length|r4), "pL", ($L|map(.pL)|add/length|r4), "BrL", ($L|br("pL"))] | @tsv
```

## Prototype stages (fork, verbatim; also saved as `.jq` files)

`stage_f_leg_features.jq`, `stage_t_ticket_count.jq` and `stage_d_dabble16.jq` hold the bodies. `jq -f` is refused here, so each was pasted inline. The drivers were:

- **P-F** `jq -c '<defs r6, legf>; legf' S/CLA-703_scripts/fixtures_legs.jsonl > S/CLA-703_scripts/expected_leg_features.jsonl`
- **P-T** `jq -c '<defs r6, legf, tcount>; .[] | .tx as $tx | (.legs |= map(legf)) | tcount | {tx: $tx} + .' S/CLA-703_scripts/fixtures_tickets.json > S/CLA-703_scripts/expected_tickets.jsonl`
- **P-DG** generator for `fixtures_dabble.json`:
  ```
  [{dx: "d1_sixteen_from_eighteen", ticket_meta: {venue: "dabble", slate_date: "2026-12-20"}, legs: ([range(0; 18) | {ticker: (["KXNHLTOTAL-26DEC20G", tostring, "-10"] | join("")), sport: "nhl", series: "KXNHLTOTAL", side: "no", event: (["26DEC20G", tostring] | join("")), venue: "dabble", is_prot: null, k_mid_first: (0.86 + . * 0.005), k_width_first: 2, k_mid_now: (0.86 + . * 0.005), k_width_now: 2, requote_age_s: 30, floor: null, move_hazard: null}] + [{ticker: "KXNHLSPREAD-26DEC20G17-H2", sport: "nhl", series: "KXNHLSPREAD", side: "no", event: "26DEC20G17", venue: "dabble", is_prot: null, k_mid_first: 0.90, k_width_first: 2, k_mid_now: 0.90, k_width_now: 2, requote_age_s: 30, floor: null, move_hazard: null}, {ticker: "KXEPLTOTAL-26DEC20ARSCHE-5", sport: "soccer", series: "KXEPLTOTAL", side: "no", event: "26DEC20ARSCHE", venue: "dabble", is_prot: null, k_mid_first: 0.96, k_width_first: 2, k_mid_now: 0.96, k_width_now: 2, requote_age_s: 30, floor: null, move_hazard: null}])}, {dx: "d2_only_fifteen", ticket_meta: {venue: "dabble", slate_date: "2026-12-20"}, legs: [range(0; 15) | {ticker: (["KXNBATOTAL-26DEC20H", tostring, "-250"] | join("")), sport: "nba", series: "KXNBATOTAL", side: "no", event: (["26DEC20H", tostring] | join("")), venue: "dabble", is_prot: null, k_mid_first: 0.92, k_width_first: 2, k_mid_now: 0.92, k_width_now: 2, requote_age_s: 30, floor: null, move_hazard: null}]}]
  ```
  (The soccer leg is included only to prove it BLOCKs; it never enters a slip.)
- **P-D** `jq -c '<defs r6, legf, dab16>; .[] | .dx as $dx | (.legs |= map(legf)) | dab16 | {dx: $dx} + .' S/CLA-703_scripts/fixtures_dabble.json > S/CLA-703_scripts/expected_dabble.jsonl`
- **P-R1** (Dec 26 replay) `jq -c '<defs r6, legf>; select(.d == "2026-12-26") | {ticker: (.l | split(":") | .[0]), sport: .sp, series: .se, side: .sd, event: .g, venue: "dabble", is_prot: null, k_mid_first: .pF, k_width_first: .wF, k_mid_now: .pL, k_width_now: .wL, requote_age_s: 0, floor: null, move_hazard: .hz, replay: true, y: .y, slate_date: .d} | legf' S/CLA-703_scripts/c703.jsonl > S/CLA-703_scripts/replay_dec26_leg_features.jsonl`
- **P-R2** `jq -s -c '<def dab16>; {ticket_meta: {venue: "dabble", slate_date: "2026-12-26", replay: true}, legs: .} | dab16' S/CLA-703_scripts/replay_dec26_leg_features.jsonl > S/CLA-703_scripts/replay_dec26_dabble16.json`
- **P-R3** `cat replay_dec26_leg_features.jsonl replay_dec26_dabble16.json | jq -n -c '<summary>' > replay_dec26_summary.json`, with summary:
  ```
  [inputs] as $A | ($A | map(select(has("leg_class")))) as $F | ($A | map(select(has("status"))) | .[0]) as $D | ($F | reduce .[] as $x ({}; .[$x.ticker] = $x.y)) as $Y | {slate_date: "2026-12-26", venue: "dabble", replay: true, n_legs: ($F | length), n_events: ($F | map(.event) | unique | length), by_class_decision: ($F | group_by([.leg_class, .decision]) | map([.[0].leg_class, .[0].decision, length])), by_tag: ($F | map(.tags[]) | group_by(.) | map([.[0], length])), keep_events: ($F | map(select(.decision == "KEEP") | .event) | unique | length), slip_status: $D.status, slip_n_available: $D.n_available, slip_n_legs: ($D.legs | length), slip_predicted_clean: $D.predicted_clean, slip_expected_misses: $D.expected_misses, slip_realised_misses: ($D.legs | map(1 - $Y[.]) | add), slip_class_mix: ($F | map(select(. as $x | $D.legs | index($x.ticker) != null)) | group_by(.leg_class) | map([.[0].leg_class, length]))}
  ```

### Stage F rules (as implemented)

1. `core6`: sport (lower-cased, `// ""`) in nba, nfl, nhl, ncaab, cbb, ncaam, ncaamb, ncaaf, mlb. `is_ncaab`: sport in the four NCAAB labels, or ticker starts with `KXNCAAMB`.
2. `leg_class`: series empty or missing → `unknown`; contains `TOTAL` → `tail_total`; matches `SPREAD|GAME` → `team_line`; side yes → `prot_yes` if the series ends in `PROT` or `is_prot == true`, else `unprot_yes_prop`; side no → `player_no`; any other side → `unknown`.
3. `requote_status`: no now-mid → MISSING; age null or > 60 s, or now-width null or > 5c → STALE; else FRESH. `p_fresh` is the now-mid only when FRESH. Mids are never capped.
4. `d_kal_day` = now − first, rounded to 1e-6 (so an exact 2c drop counts as 2c).
5. Kalshi block reasons in order: SPORT, NCAAB, CLASS_UNKNOWN, UNPROT_YES_PROP, PLAYER_NO_CEILING, EVENT_MISSING, PROT_FLOOR_96. Dabble block reasons: SPORT, EVENT_MISSING, CLASS_UNKNOWN.
6. Band: `floor_eff` = max(floor // 0, 0.85). `prot_yes` needs p ≥ max(floor_eff, 0.96) and ≤ 0.99. All other known classes need p ≥ floor_eff and ≤ 0.97.
7. Tags: NCAAB_DN2 (NCAAB, first quote tight, d_kal_day ≤ −0.02), NCAAB_TOP_TAIL (NCAAB team line or total at p_fresh ≥ 0.95; shadow only), STALE_SENSITIVE (player NO), FIRST_QUOTE_WIDE.
8. Decision order: BLOCK (venue's list non-empty) → REQUOTE (not FRESH) → DROP_SHADOW_DN2 (Dabble only) → DROP_BAND → KEEP.
9. `requote_priority` = move_hazard // 0.0865 (pooled DN2 base rate); it only orders requotes.

### Fixture results (jq)

- **Legs.** All 32 fixtures produced the intended decision (table printed in session). KEEP: f06, f08, f17, f18, f20, f21, f23, f25, f26, f28, f29, f30, f31. REQUOTE: f09, f10, f11. DROP_SHADOW_DN2: f15, f16. DROP_BAND: f19, f22. BLOCK: everything else.
- **Tickets.** t1 → PROTECTED_PICKS_REQUIRED. t2 → 4 legs (PROT YES 0.97, NHL total 0.95, NBA spread 0.93, NFL total 0.90), predicted clean fresh 0.7713, stale 0.7717; the 0.88 leg stops the budget and the REB NO is blocked. t3 → 2 legs, STALE_NOT_EVALUATED, 2 requotes pending ordered by hazard (0.15 before 0.0865); the unprotected YES prop with no mid is BLOCKed, not queued. t4 → the same-event 0.96 total beats the 0.94 spread; the NFL leg has no first mid, so predicted_clean_stale is null; the Dabble-venue leg counts as `n_venue_mismatch` 1.
- **Dabble.** d1 → OK, 16 of 18 available; the duplicate event keeps its 0.945 total over the 0.90 spread; the soccer leg BLOCKs; predicted clean 0.2105, expected misses 1.48. d2 → SHORT, no slip.

### Dec 26 replay (venue dabble; no game on or after Dec 27)

- 1,206 tracker legs on 19 events (NBA 919, NHL 287). By class and decision: player NO KEEP 423, DROP_BAND 438, REQUOTE 12; unprotected YES prop KEEP 133, DROP_BAND 195, REQUOTE 5. REQUOTE comes only from last widths over 5c (the replay sets age 0). Tags: STALE_SENSITIVE 873, FIRST_QUOTE_WIDE 204.
- Slip: OK, 16 of 19 events, 14 player NO and 2 YES props. Predicted clean 0.548, expected misses 0.59, realised misses 0. This is one slate and an anecdote only.
- A Kalshi-venue replay of this panel would KEEP nothing: every row is an unprotected YES prop or a player NO ceiling. That is why the replay ran at venue dabble.

### Stage defects and ambiguities found

1. **Dabble YES props.** The brief's band list covers boosters only (tail_total, team_line, player_no), so every Dabble YES prop would DROP_BAND. Resolved: `unprot_yes_prop` gets the booster band (0.85–0.97). On Kalshi it BLOCKs before the band check.
2. **DN2 on a wide first quote.** CLA-669 defines `k_mid_first` as the first *tight* quote. Stage F applies NCAAB_DN2 only when `first_tight` is true (f25 is KEEP). This deviates from the literal brief.
3. **Float edges.** Raw 0.92 − 0.94 is −0.01999…, which misses DN2 at exactly 2c, so `d_kal_day` is rounded to 1e-6 (f16). `p_fresh` is not rounded. A mid computed upstream as (ask + bid)/2 can land one ulp under 0.96 or over 0.97 and flip PROT_FLOOR_96 or the band. Proposal: round mids to 1e-6 when the pool is written.
4. **`//` treats false as missing.** venue false → kalshi, floor false → 0, move_hazard false → base rate, event false → missing. `is_prot` is tested with `== true`, so false and null both mean "not PROT". The Python `_alt()` mirrors this.
5. **Unknown inputs fail closed.** A missing or unknown venue is treated as Kalshi. A missing or unknown side → `unknown` → BLOCK on both venues (f32).
6. **Series substring match.** `test("TOTAL")` or `GAME` would misclassify any player series whose name contains those words as a team market. Wire an explicit series allow-list before shadow use.
7. **Odd NCAAB label on Dabble.** A `KXNCAAMB` ticker with a non-core sport label BLOCKs on Dabble with SPORT (f03). It fails closed but loses an eligible leg; normalise labels upstream.
8. **Missing CLA-669 inputs.** Stage T has no ask field, so CLA-669's drag skip (e < −0.14) and its BOOST/drag tie-break are not implemented. Ties break by ticker, ascending.
9. **Anchors and boosters share one budget.** Stage T does not force anchors in first as CLA-669 §4.3 does. Because the sort is by p_fresh, a lower-priced *PROT anchor can be dropped.
10. **One leg per event is stricter than the spec.** A same-game *PROT anchor plus a tail-total booster cannot both enter.
11. **Venue mismatch is silent.** Mismatched legs are only counted (t4). Raising an error would be safer.
12. **Stale display on wide quotes.** `predicted_clean_stale` uses `k_mid_first` even when that quote was wide. It is audit only, but it should carry the FIRST_QUOTE_WIDE count.
13. **Null comparisons in jq.** `5 >= null` and `0.96 > null` are both true, so every width and p comparison is guarded by a null test first.
14. **Python ticker sort.** The port sorts a null ticker as "" while jq sorts null first. KEEP legs always have tickers in these fixtures, so outputs agree. A null ticker should BLOCK upstream.
