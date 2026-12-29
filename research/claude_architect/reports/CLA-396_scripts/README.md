# CLA-396 scripts (follow-through on CLA-373; shadow only)

Every program below ran inline in `jq` on 2026-12-27 between 9:07 and 9:14 PM PT, in the Worker 4 parallel runner. `python3` was refused. The Python in the report (section 9) has **not** been run.

Paths are relative to `/workspace/master-betting`.
- `R=research/claude_architect/reports`
- `S300=$R/CLA-300_scripts`
- `S373=$R/CLA-373_scripts`
- `S396=$R/CLA-396_scripts`

**Holdout.** For Dec 27, the only inputs were `combo_fill` rows, pre-bet receipts and the 8:56 PM prewarm pool. No Dec 27 `settlement`, `leg_grades` or regrade row was used.

One accident is disclosed in report section 3.3. A `grep` on the tag `D26LATE_BIG_PROT_5` printed that ticket's settlement row, and its legs are on Dec 27–28 games. Two other Dec 26-dated fills also carry Dec 27+ legs (`BOWL20_ML`, `BOWL20_SPREAD80`). All three are excluded from every outcome table.

## Extracts

| file | rows | content |
|---|---:|---|
| `fills_d26_d27_mult.jsonl` | 68 | One row per Dec 26 and Dec 27 combo fill: target, posted and filled multiple, leg count, Σ ln ask, Σ ln mid, mean width, receipt flag, audit verdict. Prices only, no outcomes |
| `fill_settle_pre27.jsonl` | 673 | Fills (`src:"f"`, with leg price sums) and settlements (`src:"s"`) for slates before Dec 27 |
| `receipt_split.jsonl` | 58 | One row per pre-bet receipt (Dec 26: 26, Dec 27: 32): block counts by check, plus snapshot-derived width, empty-book, non-`*PROT` and 98c+ counts |
| `trim_counterfactual_d27.json` | 28 rows + totals | Dec 27 κ-order trim to the filled multiple (report 4.4) |

## Programs

P1, fill multiples (`fills_d26_d27_mult.jsonl`):
```
grep '"slate_date": *"2026-12-2[67]"' data/real_kalshi_combos.jsonl | jq -c 'select(.event=="combo_fill") | {d:.slate_date, t:.tag, tm:.target_multiple, fm:.filled_mult, pm:.posted_mult, stake, n:(.legs|length), la:([.legs[]|select(.side_ask!=null)|.side_ask|log]|add // 0), lm:([.legs[]|select(.side_ask!=null)|(if .side_bid!=null then (.side_bid+.side_ask)/2 else .side_ask end)|log]|add // 0), na:([.legs[]|select(.side_ask==null)]|length), w:([.legs[]|select(.side_ask!=null and .side_bid!=null)|.side_ask-.side_bid]|if length>0 then add/length else null end), rcpt:(.prebet_receipt_path != null), aud:.prebet_audit_verdict} | . + {ask_mult:((0-.la)|exp), mid_mult:((0-.lm)|exp)} | . + {ev_mid:(if .fm!=null then .fm/.mid_mult else null end), ev_ask:(if .fm!=null then .fm/.ask_mult else null end)}' > $S396/fills_d26_d27_mult.jsonl
```

P2, the second-moment wave diversification on Dec 27 (report 4.6). Input `$S373/d27_legs.jsonl`, `jq -s -c`:
```
map(select(.ask!=null)) | map(. + {m:(if .bid!=null then (.bid+.ask)/2 else .ask end), k:(.tk+":"+.sd)}) | group_by(.tag) | map({t:.[0].tag, n:length, L:(map({key:.k, value:(.m|log)})|from_entries)}) | map(. + {s:(.L|add)}) | . as $T | ([range(0;length) as $i | range(0;length) as $j | $T[$i] as $a | $T[$j] as $b | ($a.s + $b.s - ([$a.L|to_entries[]|select($b.L[.key]!=null)|.value]|add // 0))|exp] | add) as $EW2 | ($T|map(.s|exp)|add) as $EW | {tickets:($T|length), EW:$EW, EW2:$EW2, LB:($EW*$EW/$EW2), ratio:($EW/$EW2), maxP:($T|map(.s|exp)|max)}
```
Check values: EW 0.05421, EW2 0.08753, LB 0.03357, maxP 0.00817.

P3, fills joined to settlements, slates before Dec 27 (report 4.5). First the extract:
```
grep -E '"event": *"(combo_fill|settlement)"' data/real_kalshi_combos.jsonl | jq -c 'select(.slate_date < "2026-12-27") | if .event=="combo_fill" then {src:"f", oid:(.order_id//.ticket_id//.tag), d:.slate_date, t:.tag, tm:.target_multiple, fm:.filled_mult, stake, n:(.legs|length), na:([.legs[]|select(.side_ask==null)]|length), nb:([.legs[]|select(.side_bid==null)]|length), la:([.legs[]|select(.side_ask!=null)|.side_ask|log]|add // 0), lm:([.legs[]|select(.side_ask!=null)|(if .side_bid!=null then (.side_bid+.side_ask)/2 else .side_ask end)|log]|add // 0)} else {src:"s", oid:(.order_id//.ref_id), d:.slate_date, t:.tag, won, res:.result, nv:.n_void, nl:.n_legs, nm:.n_missed} end' > $S396/fill_settle_pre27.jsonl
```
Fills with null `legs` raise jq errors and are skipped, leaving 82 fills. Then the join, which excludes the three fills carrying Dec 27+ legs:
```
(map(select(.src=="s" and .oid!=null)) | reduce .[] as $r ({}; .[$r.oid] = $r)) as $S | map(select(.src=="f" and .oid!=null and (.t|IN("BOWL20_ML","BOWL20_SPREAD80","D26LATE_BIG_PROT_5")|not))) | map(. + {st:$S[.oid]}) | map(select(.st!=null and .na==0)) | map(. + {pa:(.la|exp), pm:(.lm|exp), pf:(if .fm!=null then 1/.fm elif .tm!=null then 1/.tm else null end), w:(if .st.won==true then 1 else 0 end)}) | {n:length, wins:(map(.w)|add), sum_pmid:(map(.pm)|add), sum_pask:(map(.pa)|add), sum_pfill:(map(.pf//empty)|add), slates:(map(.d)|unique), n20:(map(select(.n>=20))|length), pm20:(map(select(.n>=20)|.pm)|add), pa20:(map(select(.n>=20)|.pa)|add)}
```
Check values: n 48, wins 0, Σ p_mid 1.695, Σ p_ask 2.023, Σ 1/fill 2.244.

P4, ticket-level calibration at the ask (report 4.5). Input `$S300/shadow_placed_ticket_legs_v4.jsonl` (void-free, Dec 1–26; 0 rows carry Dec 27+ date tokens), `jq -s -c`:
```
group_by(.ticket) | map({t:.[0].ticket, tag:.[0].ticket_tag, d:.[0].slate, n:length, na:(map(select(.ask_paid==null))|length), won:(all(.result==1)), la:(map(select(.ask_paid!=null)|.ask_paid|log)|add // 0)}) | map(select(.na==0)) | map(. + {pa:(.la|exp), b:(if .n < 20 then "a<20" elif .n < 40 then "b20-39" elif .n < 70 then "c40-69" else "d70+" end)}) | {n:length, wins:(map(select(.won))|length), sum_pa:(map(.pa)|add), by_n:(group_by(.b)|map({k:.[0].b, n:length, wins:(map(select(.won))|length), epa:(map(.pa)|add*1000|round/1000)}))}
```
Check values: 248 tickets, 2 won, Σ Π ask 7.948.

P5, receipt split (`receipt_split.jsonl`, report 4.1):
```
cat research/preflight/receipts/2026-12-26/*.json research/preflight/receipts/2026-12-27/*.json | jq -c '{d:.slate_date, t:.ticket_id, at:.audited_at_pt, n:(.legs|length), b_started:([.blocks[]|select(.check=="zero_closed_settled_started")]|length), b_contra:([.blocks[]|select(.check=="no_cross_ticket_contradictions")]|length), b_dupno:([.blocks[]|select(.check=="no_duplicate_no_legs_across_tickets")]|length), b_cal:([.blocks[]|select(.check=="calibrated_model_p")]|length), b_proxy:([.blocks[]|select(.check=="unscreened_price_proxy")]|length), wide:([.ticket_snapshot.legs[]|select(.side_ask!=null and .side_bid!=null and (.side_ask - .side_bid) > 0.0501)]|length), empty:([.ticket_snapshot.legs[]|select((.side_bid==null or .side_bid < 0.30) and ((.side_ask//1) - (.side_bid//0)) >= 0.0799)]|length), noprot:([.ticket_snapshot.legs[]|select(.side=="yes" and .player!=null and (.protected!=true))]|length), p98:([.ticket_snapshot.legs[]|select(.side_ask!=null and .side_bid!=null and ((.side_ask+.side_bid)/2) >= 0.98)]|length), pp:.ticket_snapshot.protected_picks}' > $S396/receipt_split.jsonl
```
The summary groups by `d` with `veto_core = b_started + b_contra + b_dupno > 0` and `veto_full = veto_core or wide or empty or noprot or pp != true`.

P6, contradiction parse (report 4.1). `cat` both receipt folders, then `jq -s -c`:
```
[.[] | .slate_date as $d | .ticket_id as $t | .blocks[] | select(.check=="no_cross_ticket_contradictions") | .detail | capture("^(?<a>[A-Z0-9-]+) (?<sa>YES|NO) contradicts (?<b>[A-Z0-9-]+) (?<sb>YES|NO) on (?<o>.+)$") | . + {d:$d, t:$t, same_mkt:(.a==.b), same_player:((.a|split("-")[0:3]|join("-")|sub("[0-9]+$";"")) == (.b|split("-")[0:3]|join("-")|sub("[0-9]+$";"")))}] | group_by(.d) | map({d:.[0].d, n:length, same_market:(map(select(.same_mkt))|length), same_player_other_rung:(map(select(.same_mkt|not) | select(.same_player))|length), uniq_pairs:(map(.a+.b)|unique|length)})
```
The Dec 26 pairs mix `KXNBAPTSPROT` and `KXNBAPTS` series, so `same_player` returns false there. The unique detail strings show they are also same-player cross-rung pairs (report 4.1).

P7, κ-order trim to the filled multiple (`trim_counterfactual_d27.json`, report 4.4). `cat $S396/fills_d26_d27_mult.jsonl $S373/d27_legs.jsonl | jq -s -c`:
```
(map(select(.fm!=null and .d=="2026-12-27")) | reduce .[] as $f ({}; .[$f.t] = $f)) as $F | map(select(.tk!=null and .ask!=null)) | map(. + {m:(if .bid!=null then (.bid+.ask)/2 else .ask end)}) | group_by(.tag) | map(. as $g | $F[$g[0].tag] as $f | ($g | map(. + {r:((.m|log)/(.ask|log))}) | sort_by(.r)) as $s | ($s | reduce .[] as $l ({la:0, lm:0, k:0}; if (0 - .la) < ($f.fm|log) then {la:(.la + ($l.ask|log)), lm:(.lm + ($l.m|log)), k:(.k+1)} else . end)) as $tr | {t:$g[0].tag, n:($g|length), fm:($f.fm|round), stake:$f.stake, p_full:(($g|map(.m|log)|add)|exp), k_trim:$tr.k, ask_mult_trim:((0-$tr.la)|exp|round), p_trim:($tr.lm|exp)} | . + {gain:(.p_trim/.p_full|round), ev_full:(.fm*.p_full*1000|round/1000), ev_trim_at_fm:(.fm*.p_trim*1000|round/1000)}) | {rows:map({t,n,fm,k_trim,ask_mult_trim,gain,ev_full,ev_trim_at_fm}), stake:(map(.stake)|add), exp_ret_full:(map(.stake*.fm*.p_full)|add), exp_ret_trim:(map(.stake*.fm*.p_trim)|add), ew_full:(map(.p_full)|add), ew_trim:(map(.p_trim)|add)}
```
`r = ln(mid)/ln(ask) = 1 + w_mid`, so the sort keeps the lowest-waste legs first.

P8, mid calibration by width band in chronological halves (report 4.2). Input `$S300/shadow_placed_ticket_legs_v4.jsonl`, `jq -s -c`:
```
map(select(.ask_paid!=null and .trk_bid!=null and .trk_ask!=null and .phase=="pre")) | group_by(.leg+.slate) | map(.[0] + {gm:(.[0].ticker|split("-")[1])}) | map(. + {w:((.trk_ask - .trk_bid)*100|round), mid:((.trk_ask + .trk_bid)/2), half:(if .slate < "2026-12-16" then "H1_Dec01_15" else "H2_Dec16_26" end)}) | map(. + {wb:(if .w <= 1 then "w1" elif .w == 2 then "w2" elif .w == 3 then "w3" elif .w <= 5 then "w4_5" else "w6plus" end)}) | group_by(.half + "|" + .wb) | map(. as $g | ($g|map(.result - .mid)|add/length) as $dm | ($g|group_by(.gm)|map({r:(map(.result - .mid)|add), n:length})) as $c | {k:($g[0].half + "|" + $g[0].wb), n:($g|length), games:($c|length), hit:(($g|map(.result)|add)/($g|length)*1000|round/1000), mid:(($g|map(.mid)|add)/($g|length)*1000|round/1000), ask:(($g|map(.trk_ask)|add)/($g|length)*1000|round/1000), d_mid_pp:($dm*1000|round/10), se_pp:((($c|map(pow(.r - .n*$dm;2))|add)|sqrt)/($g|length)*1000|round/10), brier_mid:(($g|map(pow(.result - .mid;2))|add)/($g|length)*10000|round/10000), brier_ask:(($g|map(pow(.result - .trk_ask;2))|add)/($g|length)*10000|round/10000)})
```

P9, spread waste by leg class on Dec 27 (report 4.3). Input `$S373/d27_legs.jsonl`, `jq -s -c`:
```
map(select(.ask!=null and .bid!=null)) | group_by(.tk+.sd) | map(.[0] + {nt:length}) | map(. + {m:((.ask+.bid)/2), w:((.ask - .bid)*100|round), cls:((if .prot==true then "prot" elif .pl!=null then "player_nonprot" else "game" end) + "_" + .sd)}) | map(. + {c:((.ask/.m)|log), u:(0 - (.ask|log))}) | group_by(.cls) | map({cls:.[0].cls, unique_legs:length, ticket_legs:(map(.nt)|add), mean_w_c:((map(.w)|add/length)*10|round/10), w_gt5:(map(select(.w>5))|length), mean_ask:((map(.ask)|add/length)*1000|round/1000), waste:((map(.c*.nt)|add)/(map(.u*.nt)|add)*1000|round/1000), cost_per_ticket_leg:((map(.c*.nt)|add)/(map(.nt)|add)*10000|round/10000)})
```

P10, Dec 28 pool lint (report 4.7). Input `data/prewarm_pool/latest_pool.json` (generated 8:56 PM PT Dec 27), `jq -c`. The program flags width > 5c, empty book, ask 98c+, start within 15 minutes of generation, NCAAB, and non-`*PROT` player YES. It then sums −ln ask over the passing legs, both uncapped and keeping at most the 3 highest-mid legs per game. Body as run:
```
.generated_pt as $g | [.legs[] | {tk:.ticker, sd:.side, sp:.sport, a:.side_ask, b:.side_bid, w:(.side_ask - .side_bid), gk:.game_key, st:.start_utc, sc:.sharp_commence_utc, pr:.protected, pl:.player} | . + {m:((.a+.b)/2), start_gap_min:(if .sc!=null then (((.st[0:19]+"Z")|fromdateiso8601) - ((.sc[0:19]+"Z")|fromdateiso8601))/60 else null end), mts:((((.st[0:19]+"Z")|fromdateiso8601) - (($g[0:19]+"Z")|fromdateiso8601) - 28800)/60|round)} | . + {v_wide:(.w > 0.0501), v_empty:(.b < 0.30 and .w >= 0.0799), v_98:(.a >= 0.98), v_started:(.mts <= 15), v_sport:(.sp=="NCAAB"), v_prot:(.sd=="yes" and .pl!=null and .pr!=true)} | . + {pass:((.v_wide or .v_empty or .v_98 or .v_started or .v_sport or .v_prot)|not)}] | {n:length, pass:(map(select(.pass))|length), cap3:(map(select(.pass)) | group_by(.gk) | map(sort_by(0 - .m) | .[0:3] | map(0 - (.a|log)) | add) | add), cap3_mid:(map(select(.pass)) | group_by(.gk) | map(sort_by(0 - .m) | .[0:3] | map(.m|log) | add) | add)}
```
Note: `mts` subtracts 28,800 s because `generated_pt` is PT, parsed as if it were UTC.

P11, the width cap implied by a waste ceiling: `width_max = 2·ask·(1 − ask^w)`, evaluated for w = 0.2, 0.35 and 0.5 (report 5.3).

## Check values

- Receipts: Dec 26 26, Dec 27 32, all BLOCK. Started-game blocks: Dec 26 633 legs on 25 receipts; Dec 27 0.
- Contradiction blocks: 443 in total (Dec 26 280, Dec 27 163), 0 the same market.
- Dec 27 fills: $80.88 staked. Mid-expected return $18.02; after the κ trim, $35.65.
- Placed pre-game legs with a tracker quote, Dec 1–26: 2,815 in total, 1,277 (H1) + 1,538 (H2).
