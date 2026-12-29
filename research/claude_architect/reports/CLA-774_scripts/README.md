# CLA-774 scripts and outputs

Worker 5, Dec 28, 2026, 10:14–10:50 AM PT. Research only. Every number comes from inline `jq` (python3 is not used in this runner). `cla774_live_gate_v4.py` is an **unexecuted** port of the v4 live layer described in the report §4.

Holdout: graded rows are Dec 25 or earlier (tracker, `st635`) and Dec 26 or earlier (placed, `l765`; tickers with a Dec 27+ date token are filtered out). The 97 prewarm pool snapshots (Dec 26 19:19 → Dec 28 10:05 PT) are read for **quotes only**.

## Inputs (reused, read-only)

| File | Rows | Source |
|---|---:|---|
| `reports/CLA-635_scripts/st635.jsonl` | 29,674 | graded tracker legs Dec 3–25, first (F), H and last (L) pre-tip quotes, injury labels `fi`/`hi`/`li` |
| `reports/CLA-765_scripts/l765.jsonl` | 10,953 | placed ticket-legs Dec 3–26 with mid at placement, `mnow`/`m60` steam, teammate news `tmN`/`tmK`, lead minutes, stat `st` |
| `data/prewarm_pool/pool_2026*.json` | 97 files | quotes only |

## Outputs

| File | What |
|---|---|
| `n1_verdict_churn.jsonl` | v3 price verdict (ELIG / DEM / OUT) at the first vs last tracker quote, transitions and ELIG-at-first by quote age; live (NBA+NHL) and NCAAB; F 0.85 and 0.90 |
| `n2_injury_label.json` | hit − first mid and hit − last mid by injury-label path (first → last) |
| `n3_stack_by_live_inputs.json` | placed unique props, stacked − solo vs ask and vs mid, split by side, steam, news, lead |
| `n3b_stack_within_sport.json` | same within sport, NBA class, mid band, month half; multi-leg variant |
| `n4_pool_feasibility.jsonl` | per snapshot: v3 verdict counts at F 0.90, *PROT passes, sharp coverage, capped (1/player, 2/game, τ order) posted and fair ceilings; `legv` = per-leg verdict and mid |
| `n5_verdict_stability.json` | ELIG legs in snapshot i vs snapshot j (same day), by gap |
| `n6_dabble16_pool.jsonl` | per snapshot: 16-leg capped build by mid, Π mid, Π ask, expected misses, P(≤1 miss); the "Active" HOLD fix |
| `multiple_testing_ledger.jsonl` | 15 tested versions |

## Programs as run (absolute paths shortened to `R/` = `research/claude_architect/reports/`, `P/` = `data/prewarm_pool/`)

N1:
```
jq -s -c 'def zc(R; f): (R|length) as $n | if 2 > $n then null else (R|map(f)|add/$n) as $mu | (R|group_by(.g)|map(map(f - $mu)|add|. * .)|add) as $v | (if $v > 0 then ($mu/(($v|sqrt)/$n)*100|round/100) else null end) end; def r3: . * 1000 | round / 1000; def v($a; $m; $w; $F): if ($a > 0.9901 or $w > 0.0801 or $F - 0.0001 > $a) then "OUT" elif $F - 0.0001 > $m then "DEM" else "ELIG" end; def cell(R): (R|length) as $n | if $n == 0 then {n: 0} else {n: $n, g: (R|map(.g)|unique|length), hit: (R|map(.y)|add/$n|r3), fmid: (R|map(.fm)|add/$n|r3), lmid: (R|map(.lm)|add/$n|r3), h_fm: ((R|map(.y - .fm)|add/$n)*1000|round/10), z_fm: zc(R; .y - .fm), h_lm: ((R|map(.y - .lm)|add/$n)*1000|round/10), z_lm: zc(R; .y - .lm), br_fm: (R|map(pow(.y - .fm; 2))|add/$n*10000|round/10000), br_lm: (R|map(pow(.y - .lm; 2))|add/$n*10000|round/10000)} end; def ab: if 3 > .fh then "a_lt3h" elif 8 > .fh then "b_3_8h" elif 18 > .fh then "c_8_18h" else "d_18h_plus" end; map(select(.d > "2026-12-07" and .fm != null and .lm != null and .fh != null and .la != null) | . + {fa: (.fm + .fw/2), grp: (if .s == "ncaab" then "ncaab" else "live" end)}) as $A | [ ["live","ncaab"][] as $grp | [0.85, 0.90][] as $F | ($A|map(select(.grp == $grp) | . + {vf: v(.fa; .fm; .fw; $F), vl: v(.la; .lm; .lw; $F), ab: ab})) as $B | {grp: $grp, F: $F, trans: ($B|map(select(.vf != "OUT" or .vl != "OUT"))|group_by(.vf + ">" + .vl)|map({k: (.[0].vf + ">" + .[0].vl)} + cell(.))), elig_f_by_age: ($B|map(select(.vf == "ELIG"))|group_by(.ab)|map({ab: .[0].ab, n: length, still_elig: ((map(select(.vl == "ELIG"))|length)/length|r3), to_dem: (map(select(.vl == "DEM"))|length), to_out: (map(select(.vl == "OUT"))|length), all: cell(.), flipped: cell(map(select(.vl != "ELIG"))), stayed: cell(map(select(.vl == "ELIG")))}))} ] | .[]' R/CLA-635_scripts/st635.jsonl > R/CLA-774_scripts/n1_verdict_churn.jsonl
```
First ask is reconstructed as `fm + fw/2` (st635 stores first mid and width only).

N2:
```
jq -s -c '<zc, r3 as N1>; def cell(R): ... (as N1 plus dmid: mean(lm - fm)) ...; def lab: if .fi == null or .li == null then "na" elif .fi == "Not listed" and .li == "Not listed" then "none" elif .fi == .li then "listed_same_" + .li elif .fi == "Not listed" then "became_" + .li elif .li == "Not listed" then "cleared_from_" + .fi else "changed_" + .fi + "_to_" + .li end; map(select(.d > "2026-12-07" and .fm != null and .lm != null and .la != null and .la > 0.7999 and 0.9901 > .la and 0.0801 > .lw) | . + {lab: lab}) as $A | {by_label: ($A|group_by(.s + "|" + .lab)|map({k: (.[0].s + "|" + .[0].lab)} + cell(.))), listed_any_live_by_side: ($A|map(select(.s != "ncaab" and .lab != "na" and .lab != "none"))|group_by(.sd)|map({sd: .[0].sd} + cell(.))), changed_live: cell($A|map(select(.s != "ncaab" and (.lab|startswith("became") or startswith("cleared") or startswith("changed"))))), none_live: cell($A|map(select(.s != "ncaab" and .lab == "none")))}' R/CLA-635_scripts/st635.jsonl > R/CLA-774_scripts/n2_injury_label.json
```

N3 (N3b uses the same filters, dedupe and `dz`, with the splits named in the output):
```
jq -s -c 'def r3: . * 1000 | round / 1000; def dz(R; f): (R|map(select(.stk == 1))) as $S | (R|map(select(.stk == 0))) as $O | ($S|length) as $ns | ($O|length) as $no | if ($ns == 0 or $no == 0) then {ns: $ns, no: $no} else ($S|map(f)|add/$ns) as $ms | ($O|map(f)|add/$no) as $mo | (R|group_by(.game)|map(map(if .stk == 1 then (f - $ms)/$ns else (0 - (f - $mo))/$no end)|add|. * .)|add|sqrt) as $se | {ns: $ns, no: $no, stk_pp: ($ms*1000|round/10), solo_pp: ($mo*1000|round/10), diff_pp: (($ms - $mo)*1000|round/10), z: (if $se > 0 then (($ms - $mo)/$se*100|round/100) else null end)} end; map(select((.tk|test("-26DEC(2[7-9]|3[01])")|not) and (.sport == "nba" or .sport == "nhl") and (.cls == "PROT_FLOOR_YES" or .cls == "STD_PROP_YES" or .cls == "PROP_CEILING_NO") and .a != null and .a > 0.7999 and 0.9901 > .a and .mid != null)) | group_by(.d + "|" + .tk + "|" + .sd) | map(min_by(.T)) | map(. + {pk: (.d + "|" + (.tk|split("-")|.[2]))}) | (group_by(.pk)|map({key: .[0].pk, value: (map(.st)|unique|length)})|from_entries) as $P | map(. + {stk: (if $P[.pk] > 1 then 1 else 0 end), stm: (if (.mnow == null or .m60 == null) then "na" elif (.m60 - .mnow) > 0.0199 then "against" elif (.mnow - .m60) > 0.0199 then "for" else "flat" end), nws: (if .tmN == null then "na" elif .tmN > 0 then (if .tmK == false then "inflight" else "seen" end) else "none" end), lb: (if .lead == null then "na" elif 0 > .lead then "live" elif 60 > .lead then "lt60" elif 180 > .lead then "60_180" else "180p" end), side: (if .cls == "PROP_CEILING_NO" then "no" elif .cls == "PROT_FLOOR_YES" then "prot_yes" else "std_yes" end)}) as $A | {n: ($A|length), all_vs_ask: dz($A; .y - .a), all_vs_mid: dz($A; .y - .mid), by_side: ..., by_steam: ..., by_news: ..., by_lead: ..., pregame_flat_nonews: dz($A|map(select(.lb != "live" and .stm != "against" and .nws != "inflight")); .y - .mid), stacked_share_by_news: ..., stacked_share_by_steam: ...}' R/CLA-765_scripts/l765.jsonl > R/CLA-774_scripts/n3_stack_by_live_inputs.json
```
Unique leg = first placement (`min_by(.T)`) of each date × ticker × side. Stacked = the player (ticker segment 3) had two or more distinct stat series among that day's placed props. N3b's multi-leg variant sets stacked = two or more placed contracts of any series (including rungs of one series).

N4 (pool snapshots; the first attempt failed on `index([.sport])` inside an array context, fixed by binding `.sport as $sp`):
```
cat P/pool_2026*.json | jq -c 'def r2: . * 100 | round / 100; def ts: .[0:19] + "Z" | fromdateiso8601; (.generated_pt[0:19] + "Z" | fromdateiso8601) as $g0 | ($g0 + 8*3600) as $G | 0.90 as $F | [.legs[] | .sport as $sp | (.side_ask // 0) as $a | (.side_bid // 0) as $b | (($a + $b)/2) as $m | ($a - $b) as $w | ((.kind == "prot_prop") or (.kind == "player_prop")) as $pp | [ (if .phase != "pregame" then "B_INGAME" else empty end), (if ((.start_utc // "") | length) > 18 and (.start_utc|ts) > $G then empty elif ((.start_utc // "")|length) > 18 then "B_STARTED" else empty end), (if (["NBA","NFL","NHL","MLB","NCAAF"]|index([$sp])) == null then "B_NONCORE_OR_NCAAB" else empty end), (if $w > 0.0801 then "B_WIDE_GT8C" else empty end), (if $a > 0.9901 then "B_ASK_GT99" else empty end), (if $F - 0.0001 > $a then "B_ASK_BELOW_FLOOR" else empty end), (if .kind == "prot_prop" and .side == "yes" and (0.9599 > $a or $w > 0.0401) then "B_PROT_YES_LT96_OR_GT4C" else empty end), (if $pp and .side == "no" then "B_PLAYER_NO_CEILING" else empty end), (if .kind == "player_prop" and .side == "yes" then "B_YES_PROP_NOT_PROT" else empty end) ] as $blk | {t: (.ticker + ":" + .side), kind, side, sport, gk: .game_key, pk: (if $pp then (.ticker|split("-")|.[2]) else null end), a: $a, m: $m, w: $w, hs: (...hours to start...), sh: (.sharp_commence_utc != null), v: (if ($blk|length) > 0 then "BLOCK" elif (.sport == "NHL" or ((.injury_status // "Not listed") != "Not listed")) then "HOLD" elif $F - 0.0001 > $m then "DEM" else "ELIG" end), blk: $blk}] as $L | ($L|map(select(.v == "ELIG"))) as $E | ($L|map(select(.v != "BLOCK"))) as $N | def cap(S): reduce (S|map(. + {tau: ((.m|log)/(.a|log))})|sort_by(.tau, (0 - .m))[]) as $l ({pl: {}, gm: {}, out: []}; if (($l.pk != null and (.pl[$l.pk] // false)) or ((.gm[$l.gk] // 0) > 1)) then . else (if $l.pk != null then .pl[$l.pk] = true else . end) | .gm[$l.gk] = ((.gm[$l.gk] // 0) + 1) | .out += [$l] end) | .out; def tk(S): {n: (S|length), posted: (exp of minus sum log ask), fair: (exp of minus sum log mid)}; {gen, n, v counts, prot_pass, hs_min_elig, hs_med_elig, sharp_share_nonblock, sharp_share_prot_nonblock, elig_uncapped: tk($E), elig_capped: tk(cap($E)), nonblock_capped: tk(cap($N)), legv: ($L|map([.t, .v, .m]))}' > R/CLA-774_scripts/n4_pool_feasibility.jsonl
```
The HOLD condition here is CLA-729's (`injury_status != "Not listed"`), which wrongly holds `Active` legs; N6 measures that.

N5:
```
jq -s -c 'def r3: . * 1000 | round / 1000; map({gen, T: ((.gen[0:19] + "Z")|fromdateiso8601), day: .gen[0:10], L: (.legv|map({key: .[0], value: {v: .[1], m: .[2]}})|from_entries)}) as $S | [range(0; $S|length) as $i | range($i + 1; $S|length) as $j | select($S[$i].day == $S[$j].day) | ((($S[$j].T - $S[$i].T)/60)) as $gap | select(361 > $gap) | ($S[$i].L) as $A | ($S[$j].L) as $B | ($A|to_entries|map(select(.value.v == "ELIG"))) as $E | {gap: $gap, nE: ($E|length), gone: ($E|map(select($B[.key] == null))|length), stay: ($E|map(select($B[.key].v == "ELIG"))|length), dem: ..., hold: ..., blk: ..., mv2: (|mid_j - mid_i| > 2c), dn2: (mid fell > 2c)}] | group_by(gap bucket 0-20/20-45/45-90/90-180/180-360) | map(pooled shares)' R/CLA-774_scripts/n4_pool_feasibility.jsonl > R/CLA-774_scripts/n5_verdict_stability.json
```
`to_block` mixes legs whose game started with legs whose ask fell under F (legv stores the verdict, not the reason).

N6 (the first run used a Poisson-binomial index that read P(15–16 misses) as P(≤1 miss); fixed and re-run, file overwritten):
```
cat P/pool_2026*.json | jq -c '... same v3 BLOCK test as N4 collapsed to one boolean, select(not blocked) ... v_old: CLA-729 HOLD, v_new: HOLD only if NHL or injury_status not in ["Not listed","Active"] ...; def cap(S): (as N4 but sorted by -mid); def pbm(P): reduce P[] as $p ([1]; . as $d | [range(0; ($d|length) + 1) as $k | ((if $k > 0 then $d[$k-1] * (1 - $p) else 0 end) + (if ($d|length) > $k then $d[$k] * $p else 0 end))]);  (index k = k misses) def d16(S): (cap(S)|.[0:16]) as $T | {n, games, n_prot, p16_mid: $D[0], p16_ask, exp_miss, p_le1_miss: ($D[0] + $D[1])}; {gen, hold_active_only, elig_old, elig_new, d16_new: d16(ELIG v_new), d16_with_nhl_after_confirm: d16(ELIG v_new + NHL HOLD legs with mid >= 0.90)}' > R/CLA-774_scripts/n6_dabble16_pool.jsonl
```

Stale-verdict ticket arithmetic (report §2.1): `(1 + p_flip × (hit_flipped − stale_mid) / 0.93)^K` for K = 8, 16, using the N1 `elig_f_by_age` cells.
