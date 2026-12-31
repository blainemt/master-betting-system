# CLA-879 scripts: live / sharp / in-game layer on CLA-803 (team factor, wave exposure)

Report: `../cla-879_live_and_sharp_market_integration_follow_through_on_report_c.md`. Written 2026-12-30 by Claude Architect worker 8.

- Every number came from inline single-line `jq` programs. `python3` needs approval in this worker, so `cla879_unit_state.py` and its `--selftest` are **unexecuted**.
- No database, parquet or protected file was opened. No network call, order or RFQ. No production file edited, no daemon touched, no git command.
- Holdout: every input row is from a game before 2026-12-27.

`R` = `research/claude_architect/reports`. Type paths in full when pasting.

## Files

| File | Rows | What |
|---|---:|---|
| `tk879b.jsonl` | 166 | **Panel B.** Complete tickets rebuilt from `R/CLA-762_scripts/pl762.jsonl` (valid-book legs, tight mid `p`), kept when the row count equals `n_legs` in `R/CLA-873_scripts/tk873_reverdict.jsonl` and every leg is graded. Each leg carries `lv` (in play at placement, from `lead2 < 0` in `R/CLA-873_scripts/legs873.jsonl`), `fr`, `ph` and the gate price `pc`. `w` = slate date + first label token |
| `tk879.jsonl` | 222 | **Panel A.** Complete tickets from `legs873.jsonl` alone, priced at the CLA-806 gate price `p_leg_c`. Includes legs with no valid two-sided book. Do not use it for joint statistics (report §4) |
| `a1_ticket_stats.jsonl`, `a1_decomposition.json` | 222 / 6 blocks | Per-ticket and pooled decomposition on panel A |
| `b1_decomposition_mid.json` | 6 blocks | Pooled decomposition on panel B: all, h1, h2, tickets with an in-play leg, all-pregame tickets, without Dec 21 |
| `b2_null_sim_mid.jsonl` | 1,000 | Null draws on panel B, legs independent at their mean mid, each slate-contract drawn once. Seed 879003 |
| `b3_null_sim_mid_shift.jsonl` | 1,000 | Same with every true probability 1.13c below its mid. Seed 879004 |
| `a2_null_sim_s1.jsonl`, `a2_null_sim_s2.jsonl` | 300 + 300 | Null draws on panel A. Seeds 879001 and 20261230 |
| `nhl879.jsonl` | 1,717 | NHL tracker points legs from `R/CLA-781_scripts/g781.jsonl` (one per game, player and side; mid closest to 0.90 in 0.75–0.98), with team side `tm` (A = away, H = home), own-team goals `tg` and opponent goals `og` from `R/CLA-084_scripts/g_2026.jsonl` (scores end Dec 22), and Kalshi steam `st` |
| `n1_nhl_factor.json` | | Goal-bucket cells, same-team and opposite-team pair sums (raw and centred on goal bucket), own-steam and teammate-steam cells |
| `cla879_unit_state.py` | | Unexecuted port: price basis, unit, phase, `cla879.unit_state_audit.v1`, pair decomposition and the null simulator |
| `multiple_testing_ledger.jsonl` | 8 | Families logged by this pass |
| `t0_probe.py` | | Interpreter probe (was refused; kept for audit) |

The summaries in the report use the **first 640 rows** of `b2` and `b3` (the files were still being written when they were read). Re-running the summary on all 1,000 rows is a one-line change (`head -n 640` → `cat`).

## Definitions

- Residual r = y − p (y = 1 for a hit).
- Per ticket, with S = Σ r, S_g = Σ of r over the legs in game g, D = Σ r²: same-game pair sum = (Σ_g S_g² − D)/2, cross-game pair sum = (S² − Σ_g S_g²)/2, and (M − E)² = S².
- Phase split of the cross-game sum, with A = pregame legs and B = in-play legs: A×A and B×B use the same formula on the subset; A×B = S_A · S_B − Σ_g S_{A,g} · S_{B,g}.
- Clustered z = Σ_c x_c / √(Σ_c x_c²), where x_c is the cluster's sum. Clusters: wave `w` or date `d`. **Under the simulated null the wave version has sd 1.33; do not read it as N(0, 1).**
- NHL pair sums: per game, Σ over teams of ((Σ r)² − Σ r²)/2 for same-team pairs and the product of the two team sums for opposite-team pairs; game-clustered z as above.
- Teammate steam `tst`: mean `st` of at least two other legs in the same (game, team) with a non-null `st`.

## Programs

### Panel B build
```
cat R/CLA-873_scripts/tk873_reverdict.jsonl R/CLA-873_scripts/legs873.jsonl R/CLA-762_scripts/pl762.jsonl | jq -c -n 'reduce inputs as $r ({N:{}, PH:{}, L:{}}; if ($r|has("n_legs")) then .N[$r.ticket] = {n:$r.n_legs, o:$r.outcome} elif ($r|has("p_leg_c")) then .PH[$r.ticket + "|" + $r.leg] = {lv:(if $r.lead2 == null then null else ($r.lead2 < 0) end), fr:$r.frac, ph:$r.ph, pc:$r.p_leg_c} else .L[$r.t] += [$r] end) | .N as $N | .PH as $PH | .L | to_entries[] | .key as $t | .value as $g | ($N[$t] // null) as $m | select($m != null) | select(($g|length) == $m.n and ($g|all(.y != null and .p != null))) | {t:$t, d:$g[0].d, tag:$g[0].tag, w:($g[0].d + "|" + ($g[0].tag|split("_")[0])), o:$m.o, n:$m.n, legs:($g|map(. as $x | ($PH[$t + "|" + $x.leg] // {}) as $q | {l:$x.leg, g:$x.g, s:$x.sp, c:$x.fam, p:$x.p, y:$x.y, lv:$q.lv, fr:$q.fr, ph:$q.ph, pc:$q.pc}))}' > R/CLA-879_scripts/tk879b.jsonl
```
Check value: `{"tickets":166,"legs":6249,"waves":95,"miss":918,"expmiss":847.6,"sump":4.2,"zero_miss":0,"anylive":22,"unkphase":3,"h1":78}`.

### Null simulator (panel B; change the seed, the file and the `- 0.0113` shift for the other runs)
```
jq -s -c 'def sq: . * .; . as $TK | (reduce ($TK[] | .d as $d | .legs[] | {k:($d + "|" + .l), p}) as $e ({}; .[$e.k] += [$e.p])) as $CP | ($CP|keys) as $K | (reduce range(0; $K|length) as $i ({}; .[$K[$i]] = $i)) as $IX | ($K|map($CP[.] | add/length)) as $C | ($TK|map(. as $t | {w, d, E:(.legs|map(1-.p)|add), b:(.legs|group_by(.g)|map(map([$IX[$t.d + "|" + .l], .p])))})) as $T | foreach range(0; 1000) as $k ({x: 879003}; (reduce range(0; $C|length) as $i ({x:.x, y:[]}; ((16807 * .x) as $v | ($v - (($v/2147483647)|floor)*2147483647)) as $nx | .x = $nx | .y[$i] = (if ($nx/2147483647) < $C[$i] then 1 else 0 end))); .y as $y | ($T|map(. as $t | (.b|map(map($y[.[0]] - .[1]))) as $R | ($R|map(add)) as $G | ($G|add) as $S | ($R|map(map(sq)|add)|add) as $D | ($G|map(sq)|add) as $GG | {w:$t.w, d:$t.d, cross:(($S*$S-$GG)/2), same:(($GG-$D)/2), miss:($t.b|map(map(1 - $y[.[0]])|add)|add), E:$t.E})) as $P | {X:($P|map(.cross)|add), Sm:($P|map(.same)|add), disp:($P|map((.miss-.E)|sq)|add), M:($P|map(.miss)|add), wins:($P|map(select(.miss==0))|length), le1:($P|map(select(.miss<=1))|length), zw:((reduce $P[] as $p ({}; .[$p.w] += $p.cross))|[.[]] | (add) / ((map(sq)|add)|sqrt)), zd:((reduce $P[] as $p ({}; .[$p.d] += $p.cross))|[.[]] | (add) / ((map(sq)|add)|sqrt)), nc:($C|length)})' R/CLA-879_scripts/tk879b.jsonl > R/CLA-879_scripts/b2_null_sim_mid.jsonl
```
The generator is Park–Miller (x ← 16807·x mod 2³¹−1), exact in double precision. One state runs through all draws.

Summary check values (first 640 rows): null at mids `{"X":{"mean":0.41,"sd":52.48},"pX_le_obs":0.005,"zw":{"mean":-0.14,"sd":1.33},"p_zw_le_obs":0.027,"p_zw_le_m196":0.088,"zd":{"mean":-0.13,"sd":1},"p_zd_le_obs":0.016,"disp":{"mean":706.69,"sd":115.76},"p_disp_le_obs":0.102,"wins":{"mean":4.13,"sd":2.49},"p_wins0":0.023,"le1":{"mean":13.57,"sd":4.5}}`; shifted null `{"X":{"mean":20.99,"sd":65.68},"pX_le_obs":0.005,"p_zw_le_obs":0.009,"p_zd_le_obs":0.005,"disp":{"mean":802.89,"sd":161.07},"p_disp_le_obs":0.038,"wins":{"mean":3.52,"sd":2.01},"p_wins0":0.027}`.

### NHL panel build
```
cat R/CLA-084_scripts/g_2026.jsonl R/CLA-781_scripts/g781.jsonl | jq -c -n 'def mp: {"NJD":"NJ","TBL":"TB","SJS":"SJ","LAK":"LA"} as $m | ($m[.] // .); reduce inputs as $r ({G:{}, L:[]}; if ($r|has("gid")) then (if $r.d >= "2026-12-01" then .G["26DEC" + $r.d[8:10] + ($r.a|mp) + ($r.h|mp)] = {hg:$r.hg, ag:$r.ag, ot:$r.ot, so:$r.so} else . end) elif ($r.s == "nhl" and $r.prop == true and $r.m != null and $r.m >= 0.75 and $r.m <= 0.98) then .L += [$r] else . end) | .G as $G | .L | group_by(.g + "|" + (.l|split("-")[2]) + "|" + .side) | map(min_by((.m - 0.9) | if . < 0 then (0 - .) else . end)) | .[] | (.l|split("-")[2]) as $e | (.g[7:]) as $tm | (if ($tm|startswith($e[0:3])) and ((($tm|length) - 3) >= 2) then "A" elif ($tm|endswith($e[0:3])) then "H" elif ($tm|startswith($e[0:2])) then "A" elif ($tm|endswith($e[0:2])) then "H" else null end) as $stm | ($G[.g] // null) as $gm | {l, g, d, e:$e, tm:$stm, side, thr, m, y, st, w, qa, tg:(if $gm == null or $stm == null then null elif $stm == "H" then $gm.hg else $gm.ag end), og:(if $gm == null or $stm == null then null elif $stm == "H" then $gm.ag else $gm.hg end)}' > R/CLA-879_scripts/nhl879.jsonl
```
Check value: `{"n":1717,"games":109,"tm_null":0,"tg_have":1520,"games_tg":98,"no":1702,"hit":88.5,"mid":86.5,"st_have":1565}`. The panel matches CLA-803's NHL tracker panel (1,717 legs, 109 games).

### NHL cells
`n1_nhl_factor.json` holds every cell. Goal buckets: 0–1, 2, 3, 4, 5+. Centred residual = r minus the bucket's mean r. Steam cuts: own `st` at ±1.5c (±0.0149 to absorb float noise on exact 1.5c moves), teammates `tst` at ±0.5c.

## Traps found

1. `p_leg_c` in `legs873.jsonl` is not a probability on legs with no valid two-sided book. On legs shared with `pl762` it agrees with the mid (−0.3c).
2. A wave-clustered z of a pair-product sum is over-dispersed under the null (sd 1.33). Use date clusters or the simulator.
3. A redirect target that is still being written can end in a partial line; read it with `head -n`.
4. `g_2026.jsonl` uses NHL API team codes (NJD, TBL, SJS, LAK); Kalshi game tokens use NJ, TB, SJ, LA and are away-then-home.
5. Fixed-miss-count permutation ratios force an opposite-team deficit when same-team pairs are in excess. Residual products do not.
