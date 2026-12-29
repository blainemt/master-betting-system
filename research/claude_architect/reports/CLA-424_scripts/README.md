# CLA-424 scripts: NBA-08 (exact self-created share) failure-mode and post-mortem review

Built 2026-12-27 21:54 to about 22:30 PT by Claude Architect Worker 4. Run every command from the repo root. Inputs are other reports' extracts (read-only). No SQLite, parquet or network source was opened. No Dec 27+ result was read: the ticket table ends at Dec 26, and the box-score extracts end at Dec 25.

`python3 -c "print(1)"` was refused at the start of the session. Every number in the report comes from the inline single-line `jq` programs below, run exactly as listed. The Python in the report (section 9) is a port that **has never been executed**.

## Inputs

| File | What it is |
|---|---|
| `research/claude_architect/reports/CLA-269_scripts/audit_legs_replay.jsonl` | 10,953 real placed ticket-legs (all sports), Dec 3–26, ask `a`, outcome `y`, ticket id, stake, tag |
| `research/claude_architect/reports/CLA-145_scripts/feat145.jsonl` | 2,862 strictly-prior NBA player-game feature rows (twin `scs`, proxy `um`, `sc36`, `sc3s`, points mean/SD, minutes) plus realised `t_sc`, `t_fa` |
| `research/claude_architect/reports/CLA-145_scripts/pg145.jsonl` | 7,578 NBA box lines (2026-10-20 to 2026-12-25) |
| `research/claude_architect/reports/CLA-330_scripts/rows330.jsonl` | 2,507 player-games with CLA-330 tier, closing spread, as-of primary creator and whether he played |

## Outputs

| File | Rows | Content |
|---|---:|---|
| `legs424.jsonl` | 6,361 | NBA player-prop ticket-legs (PTS, 3PT, AST, REB, PRA, STL, BLK) joined to the box and features of the same game |
| `legs424b.jsonl` | 6,361 | + carry-forward features for legs without a same-game feature row, tier, star flag, SD cushion `cz` |
| `legs424c.jsonl` | 6,361 | + `sc3s`, `a3sh`, `scm`, `fta20` |
| `tk424.jsonl` | 244 | NBA-bearing tickets with every leg (all sports) and the rule flags on each NBA leg |
| `p1_class_tier.json` … `p10_walkforward_brier.json` | | analysis passes (report sections 3–7) |

## Programs (bodies as run)

### Stage 1: `legs424.jsonl`

```
cat research/claude_architect/reports/CLA-145_scripts/feat145.jsonl research/claude_architect/reports/CLA-330_scripts/rows330.jsonl research/claude_architect/reports/CLA-145_scripts/pg145.jsonl research/claude_architect/reports/CLA-269_scripts/audit_legs_replay.jsonl | jq -c -n 'def cl: split(" ") | map(select(. as $w | (["Jr.","Jr","Sr.","Sr","II","III","IV"] | index($w)) == null)); def nk: cl as $w | (($w[0][0:1]) + ($w[1:]|join(""))) | ascii_upcase | gsub("[^A-Z]";""); def nk2: cl as $w | (($w[0][0:1]) + ($w|last)) | ascii_upcase | gsub("[^A-Z]";""); reduce inputs as $r ({f:{},k:{},q:{},p:{},l:[]}; if ($r|has("sc3s")) then .f[$r.g+"|"+$r.id] = $r | .k[$r.d+"|"+($r.nm|nk)] = ($r.g+"|"+$r.id) | .k[$r.d+"|"+($r.nm|nk2)] //= ($r.g+"|"+$r.id) elif ($r|has("f85")) then .q[$r.g+"|"+$r.id] = $r elif ($r|has("mx")) then .p[$r.g+"|"+$r.id] = $r | .k[$r.d+"|"+($r.n|nk)] //= ($r.g+"|"+$r.id) | .k[$r.d+"|"+($r.n|nk2)] //= ($r.g+"|"+$r.id) elif ($r.sport == "nba" and ($r.tk|test("^KXNBA(PTS|3PT|AST|REB|PRA|STL|BLK)"))) then .l += [$r] else . end) | . as $S | $S.l[] | (.tk|split("-")) as $p | ($p[0]|sub("^KXNBA";"")) as $ser | ($ser|sub("PROT";"")) as $mk | ($p[2][3:]|gsub("[0-9]";"")) as $tok | ($p[3]|tonumber? // null) as $k | ($S.k[.d+"|"+$tok]) as $key | ($S.f[$key // ""]) as $F | ($S.q[$key // ""]) as $Q | ($S.p[$key // ""]) as $P | {ticket, d, tag, stake, cls, sd, tk, mk:$mk, prot:($ser|test("PROT")), k:$k, a, y, unit, team:$p[2][0:3], tok:$tok, key:$key, nm:($P.n // null), st:$P.st, min:$P.min, pts:$P.pts, ast:$P.ast, fga:$P.fga, fgm:$P.fgm, tpm:$P.tpm, um_g:$P.um, fm_g:$P.fm, scs:$F.scs, um:$F.um, sc36:$F.sc36, m20:$F.m20, sdp:$F.sdp, min20:$F.min20, fga20:$F.fga20, tp20:$F.tp20, n20:$F.n20, t_sc:$F.t_sc, t_fa:$F.t_fa, tier:$Q.tier, sp:$Q.sp, pc_nm:$Q.pc.nm, pc_played:$Q.pc.played, pc_gap:$Q.pc.gap, rk:$Q.rk, f90k:$Q.f90.k}' > research/claude_architect/reports/CLA-424_scripts/legs424.jsonl
```

Note: the `tier` written by stage 1 is CLA-330's lower-case tier; stage 2 overwrites it with this brief's upper-case tier.

### Stage 2: `legs424b.jsonl` (carry-forward features, tier, star, cushion)

```
cat research/claude_architect/reports/CLA-145_scripts/feat145.jsonl research/claude_architect/reports/CLA-424_scripts/legs424.jsonl | jq -c -n 'def cl: split(" ") | map(select(. as $w | (["Jr.","Jr","Sr.","Sr","II","III","IV"] | index($w)) == null)); def nk: cl as $w | (($w[0][0:1]) + ($w[1:]|join(""))) | ascii_upcase | gsub("[^A-Z]";""); def nk2: cl as $w | (($w[0][0:1]) + ($w|last)) | ascii_upcase | gsub("[^A-Z]";""); reduce inputs as $r ({h:{},l:[]}; if ($r|has("sc3s")) then .h[$r.nm|nk] += [$r] | (if ($r.nm|nk2) != ($r.nm|nk) then .h[$r.nm|nk2] += [$r] else . end) else .l += [$r] end) | . as $S | $S.l[] | . as $L | (if .scs != null then {src:"same_game"} else (($S.h[$L.tok] // []) | map(select(.d < $L.d)) | sort_by(.d) | last) as $c | if $c == null then {src:"none"} else {src:"carry", scs:$c.scs, um:$c.um, sc36:$c.sc36, m20:$c.m20, sdp:$c.sdp, min20:$c.min20, fga20:$c.fga20, tp20:$c.tp20, n20:$c.n20, nm:($L.nm // $c.nm), lastd:$c.d} end end) as $add | ($L + $add) | .tier = (if .scs == null then null elif .scs >= 0.35 then "HIGH" elif .scs >= 0.20 then "MID" else "LOW" end) | .star = (.tier == "HIGH" and (.m20 // 0) >= 20) | .cz = (if (.mk == "PTS" and .k != null and .m20 != null and .sdp != null) then ((.m20 - .k + 0.5) / ([.sdp, 0.30 * .m20] | max)) else null end)' > research/claude_architect/reports/CLA-424_scripts/legs424b.jsonl
```

Known stage-2 quirk: `cz` is computed for points NO legs as well as YES legs. Every rule and table that uses `cz` filters `.sd == "yes"` first, except the `cz0` column for rule V3 in `p6_rule_stability.json`, which is meaningless and is not quoted in the report.

### Stage 3: `legs424c.jsonl` (adds `sc3s`, `a3sh`, `scm`, `fta20`)

```
cat research/claude_architect/reports/CLA-145_scripts/feat145.jsonl research/claude_architect/reports/CLA-424_scripts/legs424b.jsonl | jq -c -n 'def cl: split(" ") | map(select(. as $w | (["Jr.","Jr","Sr.","Sr","II","III","IV"] | index($w)) == null)); def nk: cl as $w | (($w[0][0:1]) + ($w[1:]|join(""))) | ascii_upcase | gsub("[^A-Z]";""); def nk2: cl as $w | (($w[0][0:1]) + ($w|last)) | ascii_upcase | gsub("[^A-Z]";""); reduce inputs as $r ({f:{},h:{},l:[]}; if ($r|has("sc3s")) then .f[$r.g+"|"+$r.id] = $r | .h[$r.nm|nk] += [$r] | (if ($r.nm|nk2) != ($r.nm|nk) then .h[$r.nm|nk2] += [$r] else . end) else .l += [$r] end) | . as $S | $S.l[] | . as $L | (if .src == "same_game" then $S.f[.key] elif .src == "carry" then (($S.h[$L.tok] // []) | map(select(.d < $L.d)) | sort_by(.d) | last) else null end) as $F | . + {sc3s:$F.sc3s, a3sh:$F.a3sh, scm:$F.scm, fta20:$F.fta20}' > research/claude_architect/reports/CLA-424_scripts/legs424c.jsonl
```

### Stage 4: `tk424.jsonl` (ticket table with rule flags)

```
cat research/claude_architect/reports/CLA-269_scripts/audit_legs_replay.jsonl research/claude_architect/reports/CLA-424_scripts/legs424c.jsonl | jq -c -n 'def fl: [ (if (.mk == "PTS" or .mk == "PRA") and .sd == "yes" and .tier == "LOW" then "V1_low_creator_pts_yes" else empty end), (if .mk == "3PT" and .sd == "yes" and (.sc3s // 0) >= 0.194 then "V2_selfcreated3_3pt_yes" else empty end), (if .mk == "3PT" and .sd == "yes" and .tier == "HIGH" then "V2b_high_creator_3pt_yes" else empty end), (if (.mk == "PTS" or .mk == "PRA") and .sd == "no" and .tier == "HIGH" then "V3_high_creator_pts_no" else empty end), (if .mk == "AST" and .sd == "no" and .tier == "HIGH" then "V4_high_creator_ast_no" else empty end), (if .mk == "AST" and .sd == "yes" and .pc_played == false and .nm != .pc_nm then "V5_creator_out_ast_yes" else empty end), (if .mk == "PTS" and .sd == "yes" and .cz != null and .cz < 1.0 then "C1_pts_cushion_lt1" else empty end), (if .sd == "yes" and .prot and .a < 0.96 then "C2_prot_yes_lt96" else empty end) ]; reduce inputs as $r ({t:{},f:{}}; if ($r|has("src")) then .f[$r.ticket + "|" + $r.tk + "|" + $r.sd] = ($r|fl) else .t[$r.ticket] += [{tk:$r.tk, sd:$r.sd, y:$r.y, a:$r.a, d:$r.d, sport:$r.sport, stake:$r.stake, tag:$r.tag}] end) | . as $S | $S.t | to_entries | map(.key as $tid | .value as $L | {ticket:$tid, d:$L[0].d, stake:$L[0].stake, tag:$L[0].tag, n:($L|length), nba:($L|map(select(.sport == "nba"))|length), miss:($L|map(select(.y == 0))|length), legs:($L|map(. + {f:($S.f[$tid + "|" + .tk + "|" + .sd] // [])}))}) | .[] | select(.nba > 0) | {ticket, d, stake, tag, n, nba, miss, legs:(.legs|map({tk, sd, y, a, f}))}' > research/claude_architect/reports/CLA-424_scripts/tk424.jsonl
```

Caveat: the leg key is ticket + market ticker + side. If one ticket held the same market twice, the later flag list wins; no such case was seen.

### Analysis passes

P1 (`p1_class_tier.json`, ticket-legs by class and tier, date-clustered z):

```
jq -s -c 'def cell: (length) as $n | (map(.y)|add) as $h | (map(.a)|add) as $sa | (group_by(.d) | map((map(.y - .a)|add)) | map(. * .) | add) as $v | {n:$n, hit:(($h/$n)*1000|round/10), ask:(($sa/$n)*1000|round/10), pp:((($h-$sa)/$n)*1000|round/10), z:(if $v > 0 then ((($h-$sa)/($v|sqrt))*100|round/100) else null end), dates:(map(.d)|unique|length), brier_ask:((map((.a - .y)*(.a - .y))|add)/$n*10000|round/10000)}; map(select(.tier != null and .a != null)) | [group_by(.cls)[] | . as $c | {cls:$c[0].cls, all:($c|cell), by_tier:($c|group_by(.tier)|map({tier:.[0].tier} + cell)), star:($c|map(select(.star))|cell)}]' research/claude_architect/reports/CLA-424_scripts/legs424b.jsonl
```

P2 (`p2_market_tier.json`, ticket-legs by market × side × tier and by series): as P1 with `group_by([.mk, .sd])`, `select(length >= 40)`, sub-cells `group_by(.tier)` and `group_by(.prot)`, and extra fields `h`, `g` (games), `pl` (players).

P3 (`p3_unique_legs.json`, one row per market ticker + side, ask averaged over copies):

```
jq -s -c 'def cell: (length) as $n | (map(.y)|add) as $h | (map(.a)|add) as $sa | (group_by(.d) | map((map(.y - .a)|add)) | map(. * .) | add) as $v | {n:$n, h:$h, hit:(($h/$n)*1000|round/10), ask:(($sa/$n)*1000|round/10), pp:((($h-$sa)/$n)*1000|round/10), z:(if $v > 0 then ((($h-$sa)/($v|sqrt))*100|round/100) else null end), dt:(map(.d)|unique|length), g:(map(.g)|unique|length), pl:(map(.tok)|unique|length)}; map(select(.tier != null and .a != null)) | group_by(.tk + .sd) | map(.[0] + {a:(map(.a)|add/length), copies:length, g:(.[0].tk|split("-")[1])}) | . as $U | [["PTS","yes"],["3PT","yes"],["AST","yes"],["PRA","yes"],["REB","yes"],["PTS","no"],["3PT","no"],["AST","no"],["REB","no"]] | map(. as [$m,$s] | ($U | map(select(.mk == $m and .sd == $s))) as $c | {mk:$m, sd:$s, all:($c|cell), tiers:($c|group_by(.tier)|map({t:.[0].tier} + cell)), star:($c|map(select(.star))|cell), ask90:($c|map(select(.a >= 0.90))|group_by(.tier)|map({t:.[0].tier} + cell))})' research/claude_architect/reports/CLA-424_scripts/legs424b.jsonl
```

P4 (`p4_failure_modes.json`, realised failure mode of every unique leg with a same-game box and feature row):

```
jq -s -c 'map(select(.src == "same_game" and .a != null and .min20 != null and .sc36 != null)) | group_by(.tk + .sd) | map(.[0] + {a:(map(.a)|add/length)}) | map(. as $r | ($r.sc36/36) as $er | (if ($r.min // 0) > 0 then ($r.t_sc / $r.min) else 0 end) as $rr | .mode = (if $r.sd == "yes" then (if ($r.min // 0) < 0.75 * $r.min20 then "minutes" elif $rr < 0.6 * $er then "sc_collapse" elif ($r.fga // 0) < 0.75 * $r.fga20 then "other_volume" else "efficiency" end) else (if ($r.min // 0) > 1.15 * $r.min20 then "minutes" elif $rr > 1.5 * $er then "sc_spike" elif ($r.fga // 0) > 1.3 * $r.fga20 then "other_volume" else "efficiency" end) end)) | [group_by([.sd, (.mk|if . == "REB" or . == "STL" or . == "BLK" then "OTHER" else . end)])[] | . as $c | {sd:$c[0].sd, mk:($c[0].mk|if . == "REB" or . == "STL" or . == "BLK" then "OTHER" else . end), n:length, miss:(map(select(.y==0))|length), miss_modes:(map(select(.y==0))|group_by(.mode)|map({(.[0].mode):length})|add), hit_modes:(map(select(.y==1))|group_by(.mode)|map({(.[0].mode):length})|add), miss_by_tier:(map(select(.y==0))|group_by(.tier)|map({(.[0].tier):(group_by(.mode)|map({(.[0].mode):length})|add)})|add)}]' research/claude_architect/reports/CLA-424_scripts/legs424c.jsonl
```

P5 (`p5_ticket_counterfactuals.json`, two-sided ticket-level counterfactual per rule):

```
jq -s -c '. as $T | ["V1_low_creator_pts_yes","V2_selfcreated3_3pt_yes","V2b_high_creator_3pt_yes","V3_high_creator_pts_no","V4_high_creator_ast_no","V5_creator_out_ast_yes","C1_pts_cushion_lt1","C2_prot_yes_lt96","ANY_V"] | map(. as $R | ($T | map(. as $t | ($t.legs | map(select(if $R == "ANY_V" then (.f | map(select(startswith("V"))) | length > 0) else (.f | index($R)) != null end))) as $F | {t:$t, F:$F, fm:($F|map(select(.y == 0))|length), fh:($F|map(select(.y == 1))|length)})) as $X | ($X | map(.F[]) | map(select(.a != null))) as $FL | {rule:$R, tickets_flagged:($X|map(select((.F|length) > 0))|length), legs:($X|map(.F|length)|add), uniq:($X|map(.F[]|.tk + .sd)|unique|length), miss_removed:($X|map(.fm)|add), hits_removed:($X|map(.fh)|add), hit_rate:(if ($FL|length) > 0 then (($FL|map(.y)|add)/($FL|length)*1000|round/10) else null end), ask:(if ($FL|length) > 0 then (($FL|map(.a)|add)/($FL|length)*1000|round/10) else null end), excess_miss:(($FL|map(1 - .y)|add) - ($FL|map(1 - .a)|add) | . * 10 | round / 10), rescued_clean:($X|map(select(.t.miss > 0 and .t.miss == .fm))|length), rescued_le1:($X|map(select(.t.miss > 1 and (.t.miss - .fm) <= 1))|length), clean_tickets_touched:($X|map(select(.t.miss == 0 and (.F|length) > 0))|length), le1_tickets_touched:($X|map(select(.t.miss <= 1 and (.F|length) > 0))|length), dollars_on_flagged_tickets:($X|map(select((.F|length) > 0))|map(.t.stake)|add|.*100|round/100)})' research/claude_architect/reports/CLA-424_scripts/tk424.jsonl
```

P6 (`p6_rule_stability.json`, unique legs per rule, by date half, series and cushion): P3's `cell` plus the rule definitions of stage 4 (short names V1…V5, C1) applied to unique legs, with sub-cells `d <= 2026-12-16` / later, `prot` / not, `cz >= 1` / `cz < 1`.

P7 (`p7_universe_floors.json`, all feature rows with `min20 >= 15`; no prices):

```
jq -s -c 'def tr3: if .sc3s >= 0.194 then "hi" elif .sc3s >= 0.106 then "mid" else "lo" end; def tr: if .scs >= 0.35 then "HIGH" elif .scs >= 0.20 then "MID" else "LOW" end; def rate(c): (length) as $n | (map(select(c))|length) as $h | {n:$n, hit:(($h/([$n,1]|max))*1000|round/10)}; map(select(.min20 >= 15 and .min != null)) as $R | {u1_3pt_1plus:($R | map(select(.tp20 >= 1.5 and .tp20 < 2.5)) | group_by(tr3) | map({b:(.[0]|tr3), tp20:(map(.tp20)|add/length*100|round/100)} + rate(.tpm >= 1) + {post:(map(select(.d >= "2026-12-03"))|rate(.tpm >= 1))})), u1_3pt_2plus:($R | map(select(.tp20 >= 2.5 and .tp20 < 3.5)) | group_by(tr3) | map({b:(.[0]|tr3), tp20:(map(.tp20)|add/length*100|round/100)} + rate(.tpm >= 2) + {post:(map(select(.d >= "2026-12-03"))|rate(.tpm >= 2))})), u1_3pt_2plus_tier:($R | map(select(.tp20 >= 2.5 and .tp20 < 3.5)) | group_by(tr) | map({t:(.[0]|tr)} + rate(.tpm >= 2))), u2_pts_z15_all:($R | map(select(.m20 >= 8)) | map(. + {kk:((.m20 - 1.5 * ([.sdp, 0.3 * .m20]|max)) | floor)}) | map(select(.kk >= 3)) | group_by(tr) | map({t:(.[0]|tr)} + rate(.pts >= .kk)))}' research/claude_architect/reports/CLA-145_scripts/feat145.jsonl
```

The points pre/post split by cushion z = 1.0, 1.5 and 2.0 quoted in report section 5.2 came from an earlier run of the same program whose overall `hit` column was broken (a `length/length` bug); only its `pre` and `post` columns, which were computed correctly, are quoted.

P8 (`p8_yes_miss_list.json`): every unique missed YES PTS/3PT/AST/PRA leg with a same-game box (77 legs), with box and feature fields.

P9 (`p9_leg_reuse.json`): unique legs, copies per leg, and the distribution of missed ticket-legs by copy count.

P10 (`p10_walkforward_brier.json`, train on dates up to Dec 16, test after):

```
jq -s -c 'def br(f): (map((f - .y) * (f - .y))|add/length*100000|round/100000); map(select(.a != null and .tier != null and .sd == "yes" and (.mk == "PTS" or .mk == "3PT" or .mk == "AST" or .mk == "PRA"))) | group_by(.tk + .sd) | map(.[0] + {a:(map(.a)|add/length)}) | (map(select(.d <= "2026-12-16"))) as $tr | (map(select(.d > "2026-12-16"))) as $te | ($tr | group_by(.mk + .tier) | map({key:(.[0].mk + .[0].tier), value:((map(.y - .a)|add) / (length + 20))}) | from_entries) as $off | ($tr | (map(.y - .a)|add) / (length + 20)) as $g | {train:($tr|length), test:($te|length), test_dates:($te|map(.d)|unique|length), off:($off|map_values(.*1000|round/1000)), brier_ask:($te|br(.a)), brier_global_shift:($te|br([[.a + $g, 0.99]|min, 0.01]|max)), brier_tier_shift:($te|br([[.a + ($off[.mk + .tier] // $g), 0.99]|min, 0.01]|max)), test_hit:($te|map(.y)|add/length*1000|round/10), test_ask:($te|map(.a)|add/length*1000|round/10)}' research/claude_architect/reports/CLA-424_scripts/legs424c.jsonl
```
