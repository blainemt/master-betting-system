# CLA-892 scripts: live and sharp-market layer on the CLA-785 wave-stem rules (pass 3)

Claude Architect worker 4, Dec 30, 2026, from 03:10 AM PT. Supports `../cla-892_live_and_sharp_market_integration_follow_through_on_report_c.md`.

## Safety

- Research only. No bet, no RFQ, no Dabble slip, no production edit, no daemon touched, no git change.
- No SQLite database, `-wal`/`-shm` file or parquet file was opened. No network call.
- Holdout: every graded row is a game on Dec 3–26, 2026 (checked on `a892.jsonl`: 0 rows with a Dec 27+ or non-2026 game token). Pool snapshots (Dec 26 19:19 to Dec 29 23:53 PT) were read for prices and timestamps only; no outcome was joined to them.
- `python3` is refused in this runner. Every number came from inline jq. `cla892_stem_live_gate.py` and its test file are **unexecuted**.

`R` = `/workspace/master-betting/research/claude_architect/reports`. `S` = `R/CLA-892_scripts`. Commands below are shown with full paths, as run.

## Inputs (read only)

| File | Use |
|---|---|
| `R/CLA-785_scripts/t785_tagged_legs.jsonl` | 5,032 unique placed legs with CLA-785 stems, rung ranks, date-level R1/R2 flags, folds |
| `R/CLA-886_scripts/panel886_raw.jsonl` | 10,953 placed ticket-legs (Dec 3–26): placement ask/bid, phase `ph`, `lead2`, `frac`, tape `age`, `dm2` (60-min Kalshi mid move, half-cents), `labels`, placement epoch `T`, outcome `y` |
| `R/CLA-883_scripts/s1_pool_legs215.jsonl` | 215 prewarm pool builds, compact legs (`t,k,sp,gk,pk,a,b,m,w,blk,inj,ss,ps,st,sd,gt,mgh,oi,vol,ph,shp,sam,ifa,mp`); prices only |

## Outputs

| File | Rows | What |
|---|---:|---|
| `j892.jsonl` | 10,953 | panel886 ticket-legs + CLA-785 flags by `d|leg` (9,583 joined); `a` = placement ask, else ledger ask |
| `a892.jsonl` | 10,772 | **as-of wave tagger** output (T non-null): wave index `w` (30-min gap clusters inside one leg date), `nw/nc/nd`, stem ticket counts `sw/sc/sdn/sprev`, `r1w/r1c/r1d`, `r2w/r2c/r2d`, `reent`, `fpg`, `a0` |
| `wl892.jsonl` | 6,909 | one row per leg per wave (mean ask/bid, min `dm2`/`frac`, label union, `cnt`, `pgs`) |
| `q1_flag_asof_vs_date.json` | | date-level vs as-of flag cells, all and without NCAAB |
| `q2_reentry_phase.json` | | first entry vs re-entry by phase; flag × phase; same-leg re-buy by price change |
| `q3_reentry_decomp.json` | | pregame re-entry by class, mid-based, r2w × re, lead bucket, date, compliant classes |
| `q4_stem_steam_borrow.json` | | steam coverage borrowed across rungs / player / game; co-move; outcome cells; news, stale |
| `q5_kill_share_by_wave.jsonl` | 53 | per wave (≥ 2 tickets, no NCAAB): top stem share, max kill share, class/phase/re-entry of the killer stem |
| `q6_one_miss_tickets.json` | | 273 tickets; the 15 one-miss tickets with the missed leg's tags |
| `q7_wf_reentry_offset.json` | | walk-forward offset (train on earlier dates, shrink n/(n+200)) for re-entry arms |
| `q8_stem_rung_stability.json` | | `*PROT` YES admitted-rung status one build later and ~60 min later |
| `q9_order_durability_pairs.jsonl` | 149 | per build pair (45–90 min): mid-first vs kappa-first top-8 (one per player) |
| `q10_pool_rung_churn.json` | | rungs per stem per build, and listed-rung churn at ~1 h and 3–4 h, every leg kind |
| `q11_layered_gate_replay.json` | | class → phase → stem → steam/news layers, keep and drop cells, three universes |
| `q12_sharp_coverage_census.json` | | own / player / game sharp-price coverage and injury stamps on pool anchors, by era |
| `shadow892_pool_d29_2353.jsonl` | 242 | `stage_g892_pool.jq` on the 2026-12-29 23:53 pool (schema `cla892.stem_live_leg.v1`) |
| `stage_a892_asof_tagger.jq`, `stage_g892_pool.jq` | | stage bodies (executed inline) |
| `cla892_stem_live_gate.py`, `test_cla892_stem_live_gate.py` | | unexecuted port and tests |

## Shared definitions

`<CELL>` (clustered by game; used in q2, q3, q4, fold × phase):
```
def cell: map(select(.a != null)) | . as $R | ($R|length) as $n | if $n == 0 then {n:0} else (($R|map(.y)|add) / $n) as $h | (($R|map(.a)|add) / $n) as $p | ($h - $p) as $e | ($R|group_by(.game)|map(map(.y - .a - $e)|add)) as $g | ($g|length) as $G | (if $G > 1 then ((($g|map(. * .)|add) * $G / ($G - 1))|sqrt) / $n else null end) as $se | {n:$n, ev:$G, hit:(($h * 1000|round) / 10), ask:(($p * 1000|round) / 10), gap:(($e * 1000|round) / 10), se:(if $se != null then (($se * 1000|round) / 10) else null end)} end;
```
`<CELLB>` (used in q1, q11) is the same def with one more field at the end of the object:
```
, brier:(((($R|map((.y - .a) * (.y - .a))|add) / $n) * 10000|round) / 10000)
```
`gap` = hit − ask in pp. `se` is the cluster-robust SE of the mean residual, centred, G/(G−1) correction.

## Programs (verbatim)

### j892.jsonl
```
cat R/CLA-785_scripts/t785_tagged_legs.jsonl R/CLA-886_scripts/panel886_raw.jsonl | jq -c -n 'foreach inputs as $r ({A:{}, o:null}; if ($r|has("lg")) then .A[$r.d + "|" + $r.lg] = {stem:$r.stem, rk:$r.rk, nr:$r.nr, ntk:$r.ntk, cap:$r.cap, nt:$r.nt, r1:$r.r1, r2:$r.r2, c5:$r.cls, f:$r.f, a5:$r.a} | .o = null else (.A[$r.d + "|" + $r.leg]) as $x | .o = ({ticket:$r.ticket, tag:$r.tag, d:$r.d, leg:$r.leg, game:$r.game, sport:$r.sport, cl:$r.cl, a:($r.a // $r.la), aplc:$r.a, b:$r.b, ph:$r.ph, lead2:$r.lead2, frac:$r.frac, age:$r.age, dm2:$r.dm2, mnow:$r.mnow, labels:$r.labels, T:$r.T, y:$r.y, j:($x != null)} + ($x // {})) end; .o // empty)' > S/j892.jsonl
```
(A first build without the `la` fallback and with `sealed` was overwritten by this one.)

### a892.jsonl
```
jq -c -n '<body of stage_a892_asof_tagger.jq>' S/j892.jsonl > S/a892.jsonl
```
Parity check that printed to screen:
```
jq -s -c '{n:length, joined:(map(select(.j))|length), parity_r1:(map(select(.j))|group_by([.r1o, .r1d])|map([.[0].r1o, .[0].r1d, length])), parity_r2:(map(select(.j))|group_by([.r2o, .r2d])|map([.[0].r2o, .[0].r2d, length])), waves:(map(.d + "|" + (.w|tostring))|unique|length), dates:(map(.d)|unique|length), tickets:(map(.ticket)|unique|length), r1w:(map(select(.r1w))|length), r1c:(map(select(.r1c))|length), r1d:(map(select(.r1d))|length), r2w:(map(select(.r2w))|length), r2c:(map(select(.r2c))|length), r2d:(map(select(.r2d))|length), reent:(map(select(.reent))|length), reent_pg:(map(select(.reent))|group_by([.fpg, .pg])|map([.[0].fpg, .[0].pg, length])), pg:(group_by(.pg)|map([.[0].pg, length])), anull:(map(select(.a == null))|length), knull_cl:(map(select(.k == null))|group_by(.cl)|map([.[0].cl, length]))}' S/a892.jsonl
```
Wave census (the `t0` clock is UTC):
```
jq -s -c 'group_by(.d) | map({d:.[0].d, nd:.[0].nd, waves:(group_by(.w)|map({w:.[0].w, nt:.[0].nw, t0:(map(.T)|min|strftime("%H:%M")), legs:length, live:(map(select(.pg == "LIVE"))|length), unk:(map(select(.pg == "UNK"))|length), reent:(map(select(.reent))|length)}))}) | .[]' S/a892.jsonl
```

### wl892.jsonl
```
jq -s -c 'group_by(.d + "|" + .leg + "|" + (.w|tostring)) | map(. as $g | (map(.a)|map(select(. != null))) as $as | (map(.b)|map(select(. != null))) as $bs | (map(.dm2)|map(select(. != null))) as $dm | (map(.frac)|map(select(. != null))) as $fr | .[0] + {a:(if ($as|length) > 0 then (($as|add) / ($as|length)) else null end), b:(if ($bs|length) > 0 then (($bs|add) / ($bs|length)) else null end), dm2:(if ($dm|length) > 0 then ($dm|min) else null end), frac:(if ($fr|length) > 0 then ($fr|min) else null end), labels:(map(.labels[]?)|unique), cnt:length, T0:(map(.T)|min), pgs:(map(.pg)|unique|join("+"))} | del(.ticket, .tag, .T)) | .[]' S/a892.jsonl > S/wl892.jsonl
```

### q1_flag_asof_vs_date.json
```
jq -s -c '<CELLB> {rows:length, pgs:(group_by(.pgs)|map([.[0].pgs, length])), anull:(map(select(.a == null))|length)} as $meta | map(select(.sport != "ncaab")) as $N | {meta:$meta, all:{clean_d:(map(select((.r1d or .r2d)|not))|cell), r1d:(map(select(.r1d))|cell), r2d_only:(map(select(.r2d and (.r1d|not)))|cell), clean_c:(map(select((.r1c or .r2c)|not))|cell), r1c:(map(select(.r1c))|cell), r2c_only:(map(select(.r2c and (.r1c|not)))|cell), r1w:(map(select(.r1w))|cell), r2w_only:(map(select(.r2w and (.r1w|not)))|cell)}, nocbb:{clean_d:($N|map(select((.r1d or .r2d)|not))|cell), r1d:($N|map(select(.r1d))|cell), r2d_only:($N|map(select(.r2d and (.r1d|not)))|cell), clean_c:($N|map(select((.r1c or .r2c)|not))|cell), r1c:($N|map(select(.r1c))|cell), r2c_only:($N|map(select(.r2c and (.r1c|not)))|cell), r1w:($N|map(select(.r1w))|cell), r2w_only:($N|map(select(.r2w and (.r1w|not)))|cell), hind_r1:($N|map(select(.r1d and (.r1c|not)))|cell), hind_r2:($N|map(select(.r2d and (.r2c|not)))|cell), asof_only_r2:($N|map(select(.r2c and (.r2d|not)))|cell)}}' S/wl892.jsonl > S/q1_flag_asof_vs_date.json
```

### q2_reentry_phase.json
```
jq -s -c '<CELL> map(select(.sport != "ncaab")) | map(. + {early:(.pg == "LIVE" and (.ph == "L_0_20" or (.frac != null and 0.25 > .frac))), fl:(.r1c or .r2c), da:(if .a0 != null and .a != null then (((.a - .a0) * 100)|round) else null end)}) | {entry:{first_PRE:(map(select((.reent|not) and .pg == "PRE"))|cell), first_LIVE:(map(select((.reent|not) and .pg == "LIVE"))|cell), first_UNK:(map(select((.reent|not) and .pg == "UNK"))|cell), re_PRE_PRE:(map(select(.reent and .fpg == "PRE" and .pg == "PRE"))|cell), re_PRE_LIVE:(map(select(.reent and .fpg == "PRE" and .pg == "LIVE"))|cell), re_other:(map(select(.reent and ((.fpg == "PRE" and (.pg == "PRE" or .pg == "LIVE"))|not)))|cell)}, flag_x_phase:{clean_PRE:(map(select((.fl|not) and .pg == "PRE"))|cell), flag_PRE:(map(select(.fl and .pg == "PRE"))|cell), clean_LIVE_early:(map(select((.fl|not) and .early))|cell), flag_LIVE_early:(map(select(.fl and .early))|cell), clean_LIVE_late:(map(select((.fl|not) and .pg == "LIVE" and (.early|not)))|cell), flag_LIVE_late:(map(select(.fl and .pg == "LIVE" and (.early|not)))|cell), clean_UNK:(map(select((.fl|not) and .pg == "UNK"))|cell), flag_UNK:(map(select(.fl and .pg == "UNK"))|cell)}, re_PRE_LIVE_split:{early:(map(select(.reent and .fpg == "PRE" and .early))|cell), late:(map(select(.reent and .fpg == "PRE" and .pg == "LIVE" and (.early|not)))|cell)}, same_leg_rebuy:{dip_2c:(map(select(.da != null and -1 > .da))|cell), flat:(map(select(.da != null and 2 > .da and .da > -2))|cell), chase_2c:(map(select(.da != null and .da > 1))|cell), dip_PRE:(map(select(.da != null and -1 > .da and .pg == "PRE"))|cell), dip_LIVE:(map(select(.da != null and -1 > .da and .pg == "LIVE"))|cell), chase_PRE:(map(select(.da != null and .da > 1 and .pg == "PRE"))|cell), chase_LIVE:(map(select(.da != null and .da > 1 and .pg == "LIVE"))|cell)}}' S/wl892.jsonl > S/q2_reentry_phase.json
```

### q3_reentry_decomp.json
```
jq -s -c '<CELL> def mcell: map(select(.a != null and .b != null)) | map(. + {a:([((.a + .b) / 2), (.a - 0.025)]|max)}) | cell; map(select(.sport != "ncaab" and .pg == "PRE")) | map(. + {c6:(if .cl == "PROT_YES" then (if .a != null and .a > 0.9549 then "PROT96" else "PROTLO" end) else .cl end), grp:(if .reent then "re" else "first" end)}) | {by_class:(group_by(.c6 + "|" + .grp)|map({k:(.[0].c6 + "|" + .[0].grp)} + cell)), mid_based:{first:(map(select(.grp == "first"))|mcell), re:(map(select(.grp == "re"))|mcell)}, r2w_x_re:(group_by((if .r2w then "r2w" else "nr2w" end) + "|" + .grp)|map({k:((if .[0].r2w then "r2w" else "nr2w" end) + "|" + .[0].grp)} + cell)), by_lead:(group_by(.ph + "|" + .grp)|map({k:(.[0].ph + "|" + .[0].grp)} + cell)), by_date:(group_by(.d)|map({d:.[0].d, first:(map(select(.grp == "first"))|cell|[.n, .gap]), re:(map(select(.grp == "re"))|cell|[.n, .gap])})), compliant:{first:(map(select(.grp == "first" and (.c6 == "PROT96" or .c6 == "TAIL" or .c6 == "ML")))|cell), re:(map(select(.grp == "re" and (.c6 == "PROT96" or .c6 == "TAIL" or .c6 == "ML")))|cell)}, noncompliant:{first:(map(select(.grp == "first" and ((.c6 == "PROT96" or .c6 == "TAIL" or .c6 == "ML")|not)))|cell), re:(map(select(.grp == "re" and ((.c6 == "PROT96" or .c6 == "TAIL" or .c6 == "ML")|not)))|cell)}}' S/wl892.jsonl > S/q3_reentry_decomp.json
```

### q4_stem_steam_borrow.json
```
jq -s -c '<CELL> map(select(.sport != "ncaab")) | map(. + {ek:(.d + "|" + (.w|tostring) + "|" + .game + "|" + (.stem|split("|")[2]) + "|" + .sd), sk:(.stem + "|" + (.w|tostring)), gk:(.d + "|" + (.w|tostring) + "|" + .game), isplayer:(.leg|split(":")[0]|split("-")|length > 3)}) | . as $A | (reduce ($A[]|select(.dm2 != null)) as $r ({S:{}, E:{}, G:{}}; .S[$r.sk] += [[$r.leg, $r.dm2]] | .E[$r.ek] += [[$r.leg, $r.dm2]] | .G[$r.gk] += [[$r.leg, $r.dm2]])) as $M | $A | map(. as $r | (($M.S[$r.sk] // [])|map(select(.[0] != $r.leg))|map(.[1])) as $ss | (($M.E[$r.ek] // [])|map(select(.[0] != $r.leg))|map(.[1])) as $es | (($M.G[$r.gk] // [])|map(select(.[0] != $r.leg))|map(.[1])) as $gs | . + {sib_s:(if ($ss|length) > 0 then ($ss|min) else null end), sib_e:(if ($es|length) > 0 then ($es|min) else null end), ng:($gs|length)}) | {n:length, own:(map(select(.dm2 != null))|length), players:(map(select(.isplayer))|length), own_players:(map(select(.isplayer and .dm2 != null))|length), blind:(map(select(.dm2 == null))|length), blind_stem_cov:(map(select(.dm2 == null and .sib_s != null))|length), blind_ent_cov:(map(select(.dm2 == null and .sib_e != null))|length), blind_game_cov:(map(select(.dm2 == null and .ng > 0))|length), blind_prot:(map(select(.dm2 == null and .isprot))|length), blind_prot_ent_cov:(map(select(.dm2 == null and .isprot and .sib_e != null))|length), comove:{both:(map(select(.dm2 != null and .sib_e != null))|length), own_dn_given_sib_dn:(map(select(.dm2 != null and .sib_e != null and -1 > .sib_e))|[length, (map(select(-1 > .dm2))|length)]), own_dn_given_sib_notdn:(map(select(.dm2 != null and .sib_e != null and .sib_e > -2))|[length, (map(select(-1 > .dm2))|length)])}, outcome:{blind_sib_dn:(map(select(.dm2 == null and .sib_e != null and -1 > .sib_e))|cell), blind_sib_flat_up:(map(select(.dm2 == null and .sib_e != null and .sib_e > -2))|cell), blind_nosib:(map(select(.dm2 == null and .sib_e == null))|cell), own_dn2:(map(select(.dm2 != null and -1 > .dm2))|cell), own_dn4:(map(select(.dm2 != null and -3 > .dm2))|cell), own_flat:(map(select(.dm2 != null and .dm2 > -2 and 2 > .dm2))|cell), own_up2:(map(select(.dm2 != null and .dm2 > 1))|cell), any_dn_on_entity:(map(select((.dm2 != null and -1 > .dm2) or (.sib_e != null and -1 > .sib_e)))|cell), prot_blind_sib_dn:(map(select(.isprot and .dm2 == null and .sib_e != null and -1 > .sib_e))|cell), prot_blind_sib_ok:(map(select(.isprot and .dm2 == null and .sib_e != null and .sib_e > -2))|cell), news:(map(select(.labels|index("NEWS_IN_FLIGHT") != null))|cell), news_PRE:(map(select(.pg == "PRE" and (.labels|index("NEWS_IN_FLIGHT") != null)))|cell), stale_PRE:(map(select(.pg == "PRE" and (.labels|index("P1_STALE_QUOTE") != null)))|cell)}}' S/wl892.jsonl > S/q4_stem_steam_borrow.json
```
`dm2` is in half-cents: `-1 > .dm2` is a fall of 1c or more, `-3 > .dm2` is 2c or more.

### q5_kill_share_by_wave.jsonl
```
jq -s -c 'map(select(.sport != "ncaab")) | group_by(.d + "|" + (.w|tostring)) | map(select(.[0].nw > 1)) | map(. as $W | .[0].nw as $nw | (group_by(.stem)|map({stem:.[0].stem, tk:(map(.ticket)|unique), miss_tk:(map(select(.y == 0))|map(.ticket)|unique|length), pg:(map(.pg)|unique|join("+")), reent:.[0].reent, cl:.[0].cl, isprot:.[0].isprot, amin:(map(.a)|map(select(. != null))|min)})|map(. + {share:((.tk|length) / $nw), kill:(.miss_tk / $nw)})) as $S | ($S|max_by(.share)) as $top | ($S|max_by(.kill)) as $kt | {d:$W[0].d, w:$W[0].w, nw:$nw, live_share:(($W|map(select(.pg == "LIVE"))|length) / ($W|length)), top_share:$top.share, top_stem:$top.stem, top_cl:$top.cl, top_reent:$top.reent, top_pg:$top.pg, top_missed:($top.miss_tk > 0), top_kill:$top.kill, max_kill:$kt.kill, kill_stem:$kt.stem, kill_cl:$kt.cl, kill_pg:$kt.pg, kill_reent:$kt.reent, kill_protlo:($kt.isprot and $kt.amin != null and 0.9549 > $kt.amin), n_over:($S|map(select(.share > 0.5))|length), n_stems:($S|length)}) | .[]' S/a892.jsonl > S/q5_kill_share_by_wave.jsonl
```
Summary (screen only):
```
jq -s -c '{waves:length, over50:(map(select(.top_share > 0.5))|length), top_missed:(map(select(.top_share > 0.5 and .top_missed))|length), maxkill_over50:(map(select(.max_kill > 0.5))|length), by_type:(group_by(if .live_share == 0 then "PRE" elif .live_share > 0.5 then "LIVE_major" else "mixed" end)|map({k:(if .[0].live_share == 0 then "PRE" elif .[0].live_share > 0.5 then "LIVE_major" else "mixed" end), n:length, mean_top_share:((map(.top_share)|add) / length), over50:(map(select(.top_share > 0.5))|length), mean_max_kill:((map(.max_kill)|add) / length), kill_over50:(map(select(.max_kill > 0.5))|length), kill_stem_reent:(map(select(.max_kill > 0 and .kill_reent))|length), kill_stem_protlo:(map(select(.max_kill > 0 and .kill_protlo))|length)})), killers:(map(select(.max_kill > 0.5))|map({d, w, nw, max_kill, kill_stem, kill_cl, kill_pg, kill_reent, kill_protlo, live_share}))}' S/q5_kill_share_by_wave.jsonl
```
Over-cap stems by class (screen only):
```
jq -s -c 'map(select(.sport != "ncaab")) | group_by(.d + "|" + (.w|tostring)) | map(select(.[0].nw > 1)) | map(. as $W | .[0].nw as $nw | (group_by(.stem)|map({cl:.[0].cl, isprot:.[0].isprot, amin:(map(.a)|map(select(. != null))|min), share:((map(.ticket)|unique|length) / $nw), miss:(map(select(.y == 0))|length > 0)})) | map(. + {c6:(if .cl == "PROT_YES" then (if .amin != null and .amin > 0.9549 then "PROT96" elif .amin == null then "PROT_noask" else "PROTLO" end) else .cl end)})) | add | group_by(.c6) | map({c6:.[0].c6, stems:length, over50:(map(select(.share > 0.5))|length), over50_missed:(map(select(.share > 0.5 and .miss))|length), all100:(map(select(.share > 0.999))|length), all100_missed:(map(select(.share > 0.999 and .miss))|length)})' S/a892.jsonl
```
Two killer PROT legs checked by hand (ask unknown, not 96c+ misses):
```
jq -c 'select((.stem|test("DETJGOFF16|WASSDIGGS3")) and .y == 0) | {d, w, leg, a, b, ph, y, cl, tag}' S/a892.jsonl | sort | uniq -c | head -n 12
```

### q6_one_miss_tickets.json
```
jq -s -c 'group_by(.ticket) | map({ticket:.[0].ticket, d:.[0].d, w:.[0].w, n:length, cbb:(map(select(.sport == "ncaab"))|length), miss:(map(select(.y == 0))|length), live:(map(select(.pg == "LIVE"))|length), reent:(map(select(.reent))|length), missleg:(map(select(.y == 0))|map({leg, pg, ph, reent, fpg, r1c, r2c, r2w, cl, a, isprot, frac, dm2, labels}))}) | {tickets:length, won:(map(select(.miss == 0))|length), one_miss:(map(select(.miss == 1))|length), one_miss_detail:(map(select(.miss == 1))|map({d, n, cbb, live, reent, m:.missleg[0]})), by_type:(group_by(if .live == 0 then "PRE_only" elif .live == .n then "LIVE_all" else "mixed" end)|map({k:(if .[0].live == 0 then "PRE_only" elif .[0].live == .[0].n then "LIVE_all" else "mixed" end), n:length, won:(map(select(.miss == 0))|length), one:(map(select(.miss == 1))|length), mean_legs:((map(.n)|add) / length), mean_miss:((map(.miss)|add) / length), mean_reent:((map(.reent)|add) / length)}))}' S/a892.jsonl > S/q6_one_miss_tickets.json
```

### q7_wf_reentry_offset.json
```
jq -s -c 'def br($R; f): if ($R|length) == 0 then null else (($R|map((.y - f) * (.y - f))|add) / ($R|length)) end; map(select(.sport != "ncaab" and .pg == "PRE" and .a != null)) | map(. + {protlo:(.cl == "PROT_YES" and 0.9549 > .a)}) | . as $A | ($A|map(.d)|unique) as $D | def wf(sel): [$D[] as $d | ($A|map(select(.d < $d and sel))) as $tr | ($A|map(select(.d == $d and sel))) as $te | select(($te|length) > 0 and ($tr|length) > 49) | (($tr|map(.y - .a)|add) / ($tr|length)) as $raw | ($raw * ($tr|length) / (($tr|length) + 200)) as $dl | {d:$d, ntr:($tr|length), nte:($te|length), dl:(($dl * 1000|round) / 1000), b0:br($te; .a), b1:br($te; ([([(.a + $dl), 0.01]|max), 0.99]|min))}] | {dates:length, n:(map(.nte)|add), b0:((map(.b0 * .nte)|add) / (map(.nte)|add)), b1:((map(.b1 * .nte)|add) / (map(.nte)|add)), better:(map(select(.b0 > .b1))|length), rows:map([.d, .nte, .dl, ((.b1 - .b0) * 10000|round) / 10000])}; {re_all:wf(.reent), re_protlo:wf(.reent and .protlo), first_protlo:wf((.reent|not) and .protlo), re_notprotlo:wf(.reent and (.protlo|not)), r2w_only:wf(.r2w and (.reent|not))}' S/wl892.jsonl > S/q7_wf_reentry_offset.json
```

### q8_stem_rung_stability.json
```
jq -s -c 'sort_by(.T) | map(. as $B | {T, day: .gen[0:10], S: (.L|map(select(.k == "prot_prop" and (.t|endswith(":yes"))))|map(. as $l | ($l.t|split(":")[0]|split("-")) as $p | {stem: ($p[1] + "|" + $p[2] + "|" + ($p[0]|sub("PROT";""))), k: ($p[3]|tonumber? // null), ok: ($l.ph == "pregame" and ($l.st == null or $l.st > $B.T) and $l.a > 0.9599 and 0.9901 > $l.a and 0.0401 > $l.w and $l.b != null and $l.b > 0), st: $l.st})|group_by(.stem)|map({key: .[0].stem, value: {adm: (map(select(.ok))|map(.k)|sort), st: .[0].st, nall: length}})|from_entries)}) as $Q | def stat($i; $j): $Q[$i] as $I | $Q[$j] as $J | ($I.S|to_entries|map(select((.value.adm|length) > 0))|map(. as $e | $J.S[$e.key] as $X | (if ($e.value.st != null and ($J.T + 1) > $e.value.st) then "started" elif $X == null then "gone" elif ($X.adm|length) == 0 then "none" elif $X.adm[0] == $e.value.adm[0] then "same" elif $e.value.adm[0] > $X.adm[0] then "safer" else "tighter" end))); ([range(0; ($Q|length) - 1) as $i | select($Q[$i].day == $Q[$i + 1].day and 1500.5 > ($Q[$i + 1].T - $Q[$i].T)) | {era: (if $Q[$i].day > "2026-12-27" then "fwd" else "old" end), s: stat($i; $i + 1)}]) as $step | ([range(0; $Q|length) as $i | ([range($i + 1; $Q|length) | select($Q[.].day == $Q[$i].day and ($Q[.].T - $Q[$i].T) > 2699 and 5401 > ($Q[.].T - $Q[$i].T))]|first) as $j | select($j != null) | {era: (if $Q[$i].day > "2026-12-27" then "fwd" else "old" end), s: stat($i; $j)}]) as $hour | def agg: group_by(.era)|map({era: .[0].era, pairs: length, stems: (map(.s|length)|add), st: (map(.s[])|group_by(.)|map([.[0], length]))}); {builds: ($Q|length), multi: ($Q|map(.S|to_entries|map(.value))|{stems: (map(length)|add), with2rungs: (map(map(select(.nall > 1))|length)|add), with_adm: (map(map(select((.adm|length) > 0))|length)|add), with2adm: (map(map(select((.adm|length) > 1))|length)|add)}), step: ($step|agg), hour: ($hour|agg)}' R/CLA-883_scripts/s1_pool_legs215.jsonl > S/q8_stem_rung_stability.json
```

### q9_order_durability_pairs.jsonl
```
jq -s -c 'sort_by(.T) | map(. as $B | {T, day: .gen[0:10], C: (.L|map(select(.k == "prot_prop" and (.t|endswith(":yes")) and .ph == "pregame" and (.st == null or .st > $B.T) and .b != null and .b > 0 and .a > 0.8999 and 0.9901 > .a and 0.0801 > .w))|map({t, pk, a, m, w, kap: ((.a|log) / (.m|log))})), D: (.L|map(select(.k == "prot_prop"))|map({key: .t, value: {a, b, m, w, ph, st}})|from_entries)}) as $Q | def top8(o): o | reduce .[] as $x ({seen: {}, out: []}; if (.out|length) > 7 or .seen[$x.pk] != null then . else .seen[$x.pk] = 1 | .out += [$x] end) | .out; def st($sel; $J): ($sel|map(. as $x | $J.D[$x.t] as $y | {m0: $x.m, a0: $x.a, w0: $x.w, pres: ($y != null and $y.ph == "pregame" and ($y.st == null or $y.st > $J.T)), m1: ($y.m // null), a1: ($y.a // null), w1: ($y.w // null), b1: ($y.b // null)})) as $r | ($r|map(select(.pres))) as $p | {n: ($r|length), m0: (($r|map(.m0)|add) / ($r|length)), pass0: ($r|map(select(.a0 > 0.9599 and 0.0401 > .w0))|length), pres: ($p|length), m0p: (if ($p|length) > 0 then (($p|map(.m0)|add) / ($p|length)) else null end), m1p: (if ($p|length) > 0 then (($p|map(.m1)|add) / ($p|length)) else null end), pass1: ($p|map(select(.a1 > 0.9599 and 0.0401 > .w1 and .b1 != null and .b1 > 0))|length), drop2: ($p|map(select((.m0 - .m1) > 0.0199))|length)}; [range(0; $Q|length) as $i | select(($Q[$i].C|length) > 15) | ([range($i + 1; $Q|length) | select($Q[.].day == $Q[$i].day and ($Q[.].T - $Q[$i].T) > 2699 and 5401 > ($Q[.].T - $Q[$i].T))]|first) as $j | select($j != null) | $Q[$i].C as $C | {day: $Q[$i].day, gap: ((($Q[$j].T - $Q[$i].T) / 60)|round), nc: ($C|length), mid: st(top8($C|sort_by([(0 - (((.m * 50) + 0.000001)|floor)), (0 - .kap), .w])); $Q[$j]), kap: st(top8($C|sort_by([(0 - .kap), (0 - .m)])); $Q[$j]), ovl: (((top8($C|sort_by([(0 - (((.m * 50) + 0.000001)|floor)), (0 - .kap), .w]))|map(.t)) - ((top8($C|sort_by([(0 - .kap), (0 - .m)]))|map(.t)) as $k | (top8($C|sort_by([(0 - (((.m * 50) + 0.000001)|floor)), (0 - .kap), .w]))|map(.t)) - $k))|length)}] | .[]' R/CLA-883_scripts/s1_pool_legs215.jsonl > S/q9_order_durability_pairs.jsonl
```
Aggregation (screen only). **Its `diff_m1_by_day` field is wrong** (see desk-check D18); use the corrected pass below it.
```
jq -s -c 'def mean(f): (map(f)|map(select(. != null))) as $v | if ($v|length) == 0 then null else ((($v|add) / ($v|length)) * 10000|round) / 10000 end; def agg: {pairs:length, nc:mean(.nc), ovl:mean(.ovl), mid:{m0:mean(.mid.m0), pass0:((map(.mid.pass0)|add) / (map(.mid.n)|add)), pres:((map(.mid.pres)|add) / (map(.mid.n)|add)), m0p:mean(.mid.m0p), m1p:mean(.mid.m1p), pass1:((map(.mid.pass1)|add) / (map(.mid.n)|add)), drop2:((map(.mid.drop2)|add) / ([(map(.mid.pres)|add), 1]|max))}, kap:{m0:mean(.kap.m0), pass0:((map(.kap.pass0)|add) / (map(.kap.n)|add)), pres:((map(.kap.pres)|add) / (map(.kap.n)|add)), m0p:mean(.kap.m0p), m1p:mean(.kap.m1p), pass1:((map(.kap.pass1)|add) / (map(.kap.n)|add)), drop2:((map(.kap.drop2)|add) / ([(map(.kap.pres)|add), 1]|max))}}; {all:agg, by_day:(group_by(.day)|map({day:.[0].day} + agg)), diff_m1_by_day:(group_by(.day)|map([.[0].day, length, (((map(.mid.m1p // 0)|add) / length) - ((map(.kap.m1p // 0)|add) / length))]))}' S/q9_order_durability_pairs.jsonl
```
Corrected paired difference (pairs where both arms have survivors):
```
jq -s -c 'map(select(.mid.m1p != null and .kap.m1p != null)) as $B | {pairs:length, both:($B|length), mid_null:(map(select(.mid.m1p == null))|length), kap_null:(map(select(.kap.m1p == null))|length), diff_all:(($B|map(.mid.m1p - .kap.m1p)|add) / ($B|length)), by_day:($B|group_by(.day)|map([.[0].day, length, ((map(.mid.m1p - .kap.m1p)|add) / length)])), kap_pass0_pairs:(map(select(.kap.pass0 > 0))|length)}' S/q9_order_durability_pairs.jsonl
```
Result: 149 pairs, 135 with both arms; 13 mid-null, 14 kappa-null; pooled +0.0500; Dec 26 +0.0619 (4 pairs), Dec 27 +0.0507 (38), Dec 28 +0.0445 (48), Dec 29 +0.0541 (45).

### q10_pool_rung_churn.json
```
jq -s -c 'sort_by(.T) | map(. as $B | {T, day: .gen[0:10], S: (.L|map(select(.ph == "pregame" and (.st == null or .st > $B.T)))|map(. as $l | ($l.t|split(":")) as $q | ($q[0]|split("-")) as $p | (if ($p|length) > 3 then {ent:$p[2], last:$p[3]} else {ent:null, last:$p[2]} end) as $e | ($e.last|gsub("[^0-9.]";"")) as $dg | ($e.last|gsub("[0-9.]";"")) as $lt | {stem: ($l.k + "|" + $p[1] + "|" + (if $e.ent != null then $e.ent elif $lt == "" then "GAME" else $lt end) + "|" + ($p[0]|sub("PROT";"")) + "|" + $q[1]), kind: $l.k, k: $dg, gm: ($l.k + "|" + $p[1] + "|" + $q[1])})|group_by(.stem)|map({key: .[0].stem, value: {kind: .[0].kind, ks: (map(.k)|unique|sort), gm: .[0].gm}})|from_entries)}) as $Q | def churn($i; $j): $Q[$i].S as $I | $Q[$j].S as $J | ($I|to_entries|map(. as $e | $J[$e.key] as $X | {kind: $e.value.kind, r: (if $X == null then "gone" elif $X.ks == $e.value.ks then "same" else "diff" end)})); ([range(0; $Q|length) as $i | ([range($i + 1; $Q|length) | select($Q[.].day == $Q[$i].day and ($Q[.].T - $Q[$i].T) > 2699 and 5401 > ($Q[.].T - $Q[$i].T))]|first) as $j | select($j != null) | churn($i; $j)[]]) as $H | ([range(0; $Q|length) as $i | ([range($i + 1; $Q|length) | select($Q[.].day == $Q[$i].day and ($Q[.].T - $Q[$i].T) > 10799 and 14401 > ($Q[.].T - $Q[$i].T))]|first) as $j | select($j != null) | churn($i; $j)[]]) as $H3 | {rungs_per_stem: ($Q|map(.S|to_entries|map(.value))|add|group_by(.kind)|map({kind: .[0].kind, stems: length, multi: (map(select((.ks|length) > 1))|length)})), stems_per_game_side: ($Q|map(.S|to_entries|map(.value)|group_by(.gm)|map({kind: .[0].kind, n: length}))|add|group_by(.kind)|map({kind: .[0].kind, game_sides: length, multi: (map(select(.n > 1))|length), mean: ((map(.n)|add) / length)})), hour: ($H|group_by(.kind)|map({kind: .[0].kind, n: length, same: (map(select(.r == "same"))|length), diff: (map(select(.r == "diff"))|length), gone: (map(select(.r == "gone"))|length)})), h3: ($H3|group_by(.kind)|map({kind: .[0].kind, n: length, same: (map(select(.r == "same"))|length), diff: (map(select(.r == "diff"))|length), gone: (map(select(.r == "gone"))|length)}))}' R/CLA-883_scripts/s1_pool_legs215.jsonl > S/q10_pool_rung_churn.json
```

### q11_layered_gate_replay.json
```
jq -s -c '<CELLB> def layers: . as $U | ($U|map(select(.c6 == "PROTLO" or .c6 == "YES_PROP"))) as $d1 | ($U - $d1) as $k1 | ($k1|map(select(.pg != "PRE"))) as $d2 | ($k1 - $d2) as $k2 | ($k2|map(select(.reent or .r1c or .r2w))) as $d3 | ($k2 - $d3) as $k3 | ($k3|map(select((.dm2 != null and -1 > .dm2) or (.labels|index("NEWS_IN_FLIGHT") != null)))) as $d4 | ($k3 - $d4) as $k4 | {start:($U|cell), L1_class:{drop:($d1|cell), keep:($k1|cell)}, L2_phase:{drop:($d2|cell), keep:($k2|cell)}, L3_stem:{drop:($d3|cell), keep:($k3|cell)}, L4_steam_news:{drop:($d4|cell), keep:($k4|cell)}, L3_parts:{reent:($k2|map(select(.reent))|cell), r1c:($k2|map(select(.r1c))|cell), r2w:($k2|map(select(.r2w))|cell)}}; map(select(.sport != "ncaab" and .a != null)) | map(. + {c6:(if .cl == "PROT_YES" then (if .a > 0.9549 then "PROT96" else "PROTLO" end) else .cl end)}) | {A_all_classes:layers, B_ex_no_ceilings:(map(select(.c6 != "NO_CEIL"))|layers), C_90plus_all:(map(select(.a > 0.8999))|layers)}' S/wl892.jsonl > S/q11_layered_gate_replay.json
```

### q12_sharp_coverage_census.json
```
jq -s -c 'sort_by(.T) | map(. as $B | (.L|map(select(.ph == "pregame" and (.st == null or .st > $B.T)))) as $P | ($P|map(select(.shp))|map(.gk + "|" + (.pk // "-"))|unique) as $E | ($P|map(select(.shp))|map(.gk)|unique) as $G | ($P|map(select(.k == "prot_prop" and (.t|endswith(":yes"))))) as $A | ($A|map(select(.a > 0.9599 and 0.9901 > .a and 0.0401 > .w and .b != null and .b > 0))) as $AD | {era:(if .gen > "2026-12-28T11:40" then "new" else "old" end), prot:($A|length), prot_shp:($A|map(select(.shp))|length), adm:($AD|length), adm_shp:($AD|map(select(.shp))|length), adm_ent:($AD|map(select(.shp or ((.gk + "|" + (.pk // "-")) as $k | $E|index($k) != null)))|length), adm_game:($AD|map(select(.shp or (.gk as $k | $G|index($k) != null)))|length), adm_sam_le10:($AD|map(select(.shp and .sam != null and 10.01 > .sam))|length), adm_sam_null:($AD|map(select(.shp and .sam == null))|length), adm_ifa:($AD|map(select(.ifa != null))|length), adm_inj:($AD|map(select(.inj != null and .inj != "null"))|length), lines:($P|map(select(.k != "prot_prop"))|length), lines_shp:($P|map(select(.k != "prot_prop" and .shp))|length)}) | group_by(.era) | map({era:.[0].era, builds:length, prot:(map(.prot)|add), prot_shp:(map(.prot_shp)|add), adm:(map(.adm)|add), adm_shp:(map(.adm_shp)|add), adm_ent:(map(.adm_ent)|add), adm_game:(map(.adm_game)|add), adm_sam_le10:(map(.adm_sam_le10)|add), adm_sam_null:(map(.adm_sam_null)|add), adm_ifa:(map(.adm_ifa)|add), adm_inj:(map(.adm_inj)|add), lines:(map(.lines)|add), lines_shp:(map(.lines_shp)|add)})' R/CLA-883_scripts/s1_pool_legs215.jsonl > S/q12_sharp_coverage_census.json
```
Sharp-age distribution on pregame game lines (screen only):
```
jq -s -c 'map(. as $B | {era:(if .gen > "2026-12-28T11:40" then "new" else "old" end), S:(.L|map(select(.k != "prot_prop" and .ph == "pregame" and (.st == null or .st > $B.T)))|map(if (.shp|not) then "none" elif .sam == null then "null" elif 5.01 > .sam then "le5" elif 10.01 > .sam then "le10" elif 20.01 > .sam then "le20" else "gt20" end))}) | group_by(.era) | map({era:.[0].era, d:(map(.S[])|group_by(.)|map([.[0], length]))})' R/CLA-883_scripts/s1_pool_legs215.jsonl
```

### shadow892_pool_d29_2353.jsonl
```
tail -n 1 R/CLA-883_scripts/s1_pool_legs215.jsonl | jq -c '<body of stage_g892_pool.jq>' > S/shadow892_pool_d29_2353.jsonl
```
Summary (screen only):
```
jq -s -c '{rows:length, verdict:(group_by(.verdict)|map([.[0].verdict, length])), by_cls:(group_by(.cls)|map({cls:.[0].cls, n:length, v:(group_by(.verdict)|map([.[0].verdict, length]))})), reasons:(map(.reasons[])|group_by(.)|map([.[0], length])), nonncaab:(map(select(.sport != "NCAAB"))|{n:length, verdict:(group_by(.verdict)|map([.[0].verdict, length])), reasons:(map(.reasons[])|group_by(.)|map([.[0], length]))}), anchors:(map(select(.anchor_rank != null))|sort_by(.anchor_rank)|map({r:.anchor_rank, t, a, b, m, w, kap, lead_min, inj_age_min, verdict, reasons})), inj_age:(map(select(.cls == "PROT_YES" and .inj_age_min != null))|map(.inj_age_min)|[min, max, length])}' S/shadow892_pool_d29_2353.jsonl | cut -c1-5000
```

### Other screen-only passes
Fold × phase split of flagged legs:
```
jq -s -c '<CELL> map(select(.sport != "ncaab")) | map(. + {fold:(if "2026-12-08" > .d then "F1" elif "2026-12-15" > .d then "F2" elif "2026-12-22" > .d then "F3" else "F4" end), fl:(.r1d or .r2d), flc:(.r1c or .r2c)}) | {flag_d_by_fold_phase:(map(select(.fl))|group_by(.fold + "|" + .pg)|map({k:(.[0].fold + "|" + .[0].pg)} + cell)), clean_by_fold_phase:(map(select(.fl|not))|group_by(.fold + "|" + .pg)|map({k:(.[0].fold + "|" + .[0].pg)} + cell)), flag_c_by_fold_PRE:(map(select(.flc and .pg == "PRE"))|group_by(.fold)|map({k:.[0].fold} + cell)), nesting:{}}' S/wl892.jsonl
```
Date-level paired t of the pregame re-entry gap (dates with ≥ 10 first and ≥ 10 re-entry wave-legs):
```
jq -s -c 'map(select(.sport != "ncaab" and .a != null)) | map(. + {protlo:(.cl == "PROT_YES" and 0.9549 > .a), grp:(if .pg == "PRE" then (if .reent then "re" else "first" end) else "x" end)}) | (group_by(.d)|map(select((map(select(.grp == "first"))|length) > 9 and (map(select(.grp == "re"))|length) > 9))|map({d:.[0].d, f:(map(select(.grp == "first"))|((map(.y - .a)|add) / length)), r:(map(select(.grp == "re"))|((map(.y - .a)|add) / length)), nr:(map(select(.grp == "re"))|length), f2:(map(select(.grp == "first" and (.protlo|not)))|((map(.y - .a)|add) / ([length, 1]|max))), r2:(map(select(.grp == "re" and (.protlo|not)))|((map(.y - .a)|add) / ([length, 1]|max)))})) as $D | ($D|map(.r - .f)) as $x | ($D|map(.r2 - .f2)) as $x2 | def tt($v): ($v|length) as $n | (($v|add) / $n) as $m | (($v|map((. - $m) * (. - $m))|add) / ($n - 1)|sqrt) as $s | {n:$n, mean:(($m * 1000|round) / 10), sd:(($s * 1000|round) / 10), t:(($m / ($s / ($n|sqrt)) * 100|round) / 100), neg:($v|map(select(0 > .))|length)}; {all:tt($x), ex_protlo:tt($x2), rows:($D|map([.d, .nr, (((.r - .f) * 1000|round) / 10), (((.r2 - .f2) * 1000|round) / 10)]))}' S/wl892.jsonl
```
Cross-slate stems, R1 split, live re-entries:
```
jq -s -c 'map(select(.sport != "ncaab")) | {cross_slate:(group_by(.stem|split("|")[1:]|join("|"))|map(select((map(.d)|unique|length) > 1))|length), stems:(map(.stem)|unique|length), r1_split:{r1w:(map(select(.r1w))|length), r1c_not_w:(map(select(.r1c and (.r1w|not)))|length), r1d_not_c:(map(select(.r1d and (.r1c|not)))|length)}, live_reent_share:{live:(map(select(.pg == "LIVE"))|length), live_reent:(map(select(.pg == "LIVE" and .reent))|length), live_reent_fromPRE:(map(select(.pg == "LIVE" and .reent and .fpg == "PRE"))|length)}, nest_live:(map(select(.r1c and .pg == "LIVE"))|length), reent_gap_min:(map(select(.reent and .pg == "PRE"))|length)}' S/wl892.jsonl
```
Flags by class:
```
jq -s -c 'map(select(.sport != "ncaab")) | {r1w_by_cl:(map(select(.r1w))|group_by(.cl)|map([.[0].cl, length])), r1x_by_cl:(map(select(.r1c and (.r1w|not)))|group_by(.cl)|map([.[0].cl, length])), r1x_pg:(map(select(.r1c and (.r1w|not)))|group_by(.pg)|map([.[0].pg, length])), r2w_by_cl:(map(select(.r2w))|group_by(.cl)|map([.[0].cl, length])), reent_by_cl:(map(select(.reent))|group_by(.cl)|map([.[0].cl, length])), all_by_cl:(group_by(.cl)|map([.[0].cl, length]))}' S/wl892.jsonl
```

## Desk-check of the two stages (verified counts)

| # | Finding | Verified on real data | Changes a computed number? |
|---|---|---|---|
| D1 | A strike-less 3-segment prop (`KXNBA2DPROT-<event>-NYKKTOWNS32`) is parsed as a game line: entity `NYKKTOWNS`, rung 32 (the jersey number). Hits the pool stage, q10 and `pstem`. | Pools: 54 leg-rows in 215 builds, 3 admitted, 1 in the latest pool (BLOCK). Placed panel: 0 props (the 21 three-segment non-line rows are first-half moneylines, parsed correctly) | No. Live effect: one-leg-per-player dedupe and player-level borrow miss the match |
| D2 | `sub("PROT";"")` and `endswith("PROT")` act on the series only | a892: 10 Protas legs, 0 misread; 0 series with PROT anywhere but the suffix in a892 and in 215 pools | No |
| D3 | Pool G4 blocks every `inj` value other than "Not listed"/"null", so "Active" blocks | 215 builds: Active 3,217, Day-To-Day 1,240, Questionable 192, Not listed 26,924, "null" 3,923 `*PROT` leg-rows. Latest pool holds only Not listed (56) and "null" (186) | No (0 BLOCK_INJ_LISTED in the shadow file). Fix: add "Active" to the pass list |
| D4 | The string "null" passes G4 (fail-open); a JSON null would block | 3,923 leg-rows across builds; 1 PROT_YES in the latest pool (the D1 leg) | No. Only INJ_FETCH_AT_SUBMIT guards it |
| D5 | `lead_min` uses `st` only; the model tip `gt` is 600 s earlier | Latest pool: 56 legs with `gt` before `st`; 0 flip at the 10-minute line (minimum lead 516 min) | No. Fix: lead from min(st, gt) |
| D6 | Phase/start conflict: `ph` live while `st` is over an hour ahead | 3 legs in the latest pool (lead +906 min), 18 of 4,727 non-pregame leg-rows in 215 builds | No (the stage tests `ph` first). `lead_min` prints positive on those rows |
| D7 | Anchor rank includes HOLD legs (anything not BLOCK) | Latest pool: 0 HOLD rows; 3 ranked anchors, all ELIGIBLE_PENDING_SUBMIT_CHECKS | No |
| D8 | One-per-player key is the player code without the game | 0 players on two games in the latest pool | No |
| D9 | `b == null or b == 0` one-sided test never fires; the class chain is `elif`, so only the first failing price test is reported | 0 leg-rows with null or zero bid in 215 builds | No |
| D10 | Width at exactly 4c is stored as 0.040000000000000036 on many rows | 8,589 `*PROT` leg-rows within 1e-4 of 4c; 5,262 stored above 0.04. The 0.0401 guard admits them; 0 PROT rows with ask ≥ 96c and width > 4c in the latest pool | No |
| D11 | Lines share one 0.90–0.97 mid band, so a 97.5c spread NO is OUT_OF_BAND → BLOCK | 24 non-NCAAB OUT_OF_BAND rows in the shadow file | Shadow verdict counts only (design choice) |
| D12 | Tagger groups by the leg date `d`, not the ticket: multi-date tickets are split into fragments and `nw`/`nc` count only tickets with a leg on that date | 17 tickets, 520 rows; 72 per-date waves vs 60 global 30-min clusters; 7 clusters span more than one date; 142 of 2,346 `r2w` ticket-leg flags sit on those tickets. Stems never cross dates (0) | Yes, slightly: R2 caps on up to 6.1% of `r2w` flags. `reent`/R1 unaffected |
| D13 | Single-linkage wave clustering can chain | 1 wave spans 90 min | No |
| D14 | Rows with null `T` are dropped before tagging | 181 rows, 4 tickets (277 → 273) | Parity with CLA-785 R2 only |
| D15 | `a0` is the earliest prior same-leg ask even when it is null | 14 re-entry rows have `a0` null although a later prior row had an ask (2,412 rows have `a0`) | Negligible (same-leg re-buy cells) |
| D16 | wl892 takes `pg`/`ph`/`lead2` from the first-listed ticket of a wave-leg | 60 mixed rows (56 without NCAAB): LIVE+PRE → 24 LIVE, 15 PRE; PRE+UNK → 12 PRE, 7 UNK; LIVE+UNK → 2 UNK | Phase cells by at most 0.9% of wave-legs |
| D17 | q5 `max_by(.share)` breaks ties arbitrarily; `nw` includes NCAAB-only tickets | 43 of 53 waves tie at the top share; 6 NCAAB-only tickets, 3 waves with a different non-NCAAB ticket count | **Yes: do not quote `top_missed` (10 of 33).** Tie-free: 33 waves have a stem on over half the tickets; in 25 at least one such stem missed; in 22 a max-share stem missed. `max_kill > 0.5` in 22 waves is unaffected |
| D18 | q9 aggregation `diff_m1_by_day` uses `m1p // 0`, so a pair with no survivors counts as a 0 mid | 13 mid-null and 14 kappa-null pairs of 149 | **Yes: the printed by-day differences (0.031, 0.046, 0.059, 0.053) are wrong.** Paired on 135 pairs: +0.0619, +0.0507, +0.0445, +0.0541; pooled +0.0500. Sign 4 of 4 unchanged |
| D19 | q8 `ok` treats a null start as not started | 0 such `*PROT` rows in 215 builds | No |
| D20 | PROT legs with unknown ask: downstream `c6` calls them PROTLO, `cell` drops them, q5 sets `kill_protlo` false | 430 PROT ticket-leg rows with null ask; 2 killer stems (Goff pass yards Dec 20, Diggs receptions Dec 26 wave 5) are ask-unknown, not 96c+ misses | Interpretation of the q5 `kill_protlo` count only |

Verification one-liners are in the session log; the counts above are their outputs.

## jq traps met in this pass

- An object literal mixing several `key:(map(select(.t == "…:yes" or …))|.[0:4])` fields failed to compile ("unexpected ':'", "May need parentheses around object key expression"); the cause was not isolated. Rewritten as a stream of `select(...)` rows.
- `(.x // 0)` inside a mean turns a missing value into a real zero (D18). Filter nulls first.
- `max_by` on a field with ties returns one of the tied elements; count ties before reading its attributes (D17).
- `strftime` prints UTC; the wave census `t0` is not Pacific Time.
