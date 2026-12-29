# CLA-465 scripts: "Not found" failure-mode post-mortem

Support files for `../cla-465_failure_mode_and_post_mortem_review_not_found.md`. Run on 2026-12-27, 10:57–11:30 PM PT, by Claude Architect worker 8.

- Every program ran as a single-line inline `jq` from the repo root (`/workspace/master-betting`). `python3 -c` needed approval, so no Python ran. The Python in report section 8 is unexecuted.
- No SQLite database was opened. Only fill, accept and close events (no leg results) were read from `data/real_kalshi_combos.jsonl`. All graded legs come from the CLA-453/457 extracts (Dec 3–26), and a ticker date-token check found 0 legs dated Dec 27 or later.
- `S` = `research/claude_architect/reports/CLA-465_scripts`, `R` = `research/claude_architect/reports`. Paths below are written short. The commands that ran used the full relative paths.

## Stage 0: join quotes, engine flags and the CLA-054 tracker snapshot (`legs465.jsonl`)

```
cat R/CLA-453_scripts/legs453.jsonl R/CLA-457_scripts/legs457.jsonl R/CLA-054_scripts/ft_last_pretip.jsonl | jq -c -n 'reduce inputs as $r ({Q:{}, T:{}, L:[]}; if ($r|has("qc")) then .Q[$r.ticket+"|"+$r.tk+"|"+$r.sd] = $r elif ($r|has("l")) then .T[$r.l] = $r else .L += [$r] end) | .Q as $Q | .T as $T | .L[] | ($Q[.ticket+"|"+.tk+"|"+.sd] // {}) as $q | ($T[.tk+":"+.sd] // null) as $t | {ticket, tag, d, ts, tk, sd, sport, cls, mod, tier, game, pl, stat, st, y, stake, a_aud:.a, a:$q.a, b:$q.b, w:$q.w, mid:$q.mid, qc:$q.qc, fev:$q.fev, placer:$q.placer, mp:$q.mp, cp:$q.cp, pe:.p_engine, tm:(if $t then $t.m else null end), ta:(if $t then $t.a else null end), tt:(if $t then $t.t else null end), f:([.f[]?]), sealed:((.tk|split("-")[1][0:7]) as $dt | ($dt|test("^26DEC(2[7-9]|3[01])")))}' > S/legs465.jsonl
```
Check: 10,953 rows, sealed 0; qc TIGHT 6,639 / WIDE_5_7C 938 / WIDE_BID_BACKED 203 / EMPTY_BOOK 253 / NO_BID 450 / OUT_OF_BAND 1,123 / NO_FILL_ROW 1,347; `a` null 1,472. (The CLA-054 snapshot covers only 5 series. Stage 1 replaces it.)

## Stage 1: tracker rows for placed tickers (`placed_tickers.txt`, `trk_rows.jsonl`)

```
jq -r '.tk' S/legs465.jsonl | sort -u > S/placed_tickers.txt
grep -F -f S/placed_tickers.txt research/forward_tracker/log.jsonl | jq -c '{l:.leg, tk:.ticker, t:.logged_at, tip:.tip, a:.ask, b:.bid, mp:.model_p, cp:.cal_p, inj:(.injury // null), src:.src}' > S/trk_rows.jsonl
```
Check: 5,521 tickers and 17,944 rows. Series: KXNBA3PT 2,727, KXNBAAST 1,854, KXNBAPTS 3,297, KXNBAREB 3,686, KXNCAAMBGAME 261, KXNCAAMBSPREAD 2,029, KXNCAAMBTOTAL 2,239, KXNHLPTS 1,851. `grep -F` matches substrings, so `-PTS-1` also hits `-PTS-15`. Joins key on the exact `leg` field, which removes those false matches.

## Stage 2: as-of tracker fields and ticket flags (`legs465b.jsonl`)

```
cat R/CLA-457_scripts/tk457.jsonl S/trk_rows.jsonl S/legs465.jsonl | jq -c -n 'reduce inputs as $r ({F:{}, P:{}, T:{}, L:[]}; if ($r|has("legs")) then (reduce $r.legs[] as $g (.; .F[$r.ticket+"|"+$g.tk] = {f:$g.f, rp:$g.rp, rgm:$g.rgm}) | .P[$r.ticket] = {pp:$r.pp, yp:$r.yp, fm:$r.fm, pm:$r.pm}) elif ($r|has("src") and has("l")) then .T[$r.l] += [$r] else .L += [$r] end) | .F as $F | .P as $P | .T as $T | .L[] | (.ts[0:19]) as $ts | (($T[.tk+":"+.sd] // []) | map(select(.l != null))) as $R | ($R | map(select(.t[0:19] < $ts)) | sort_by(.t)) as $pre | ($pre|last) as $lp | . + ($F[.ticket+"|"+.tk] // {f:[], rp:null, rgm:null}) + {tn:($R|length), tpre:($pre|length), tl_t:($lp.t // null), tl_a:($lp.a // null), tl_b:($lp.b // null), tl_mp:($lp.mp // null), tl_cp:($lp.cp // null), tl_inj:($lp.inj // null), tz:(.ts[19:]), pp:($P[.ticket].pp // "absent"), yp:$P[.ticket].yp, fm:$P[.ticket].fm, pm:$P[.ticket].pm}' > S/legs465b.jsonl
```
Check: tn 0 on 5,947 legs, tpre 0 on 6,026, cal p before placement on 4,927. `ts` null on 181 legs (4 tickets); a `" PT"` suffix on 85 legs (2 tickets). Placement and tracker times are both PT (`-08:00`), so the first-19-character string comparison is valid. The 85 `" PT"` legs use a space separator, so same-day tracker rows sort after them (conservative). **The `pp` field here is CLA-457's value and folds `false` into `"absent"`. Use `p6_pp_status.json` instead.**

## Pass 1: leg calibration by flag (`p1_flag_cells.json`)

```
jq -s -c 'def px: (.a // .tl_a); def flags: [ (if .a == null then "NF_ASK" else empty end), (if .qc == "NO_FILL_ROW" then "NF_FILLROW" else empty end), (if .qc == "NO_BID" then "NF_BID" else empty end), (if .tpre == 0 then "NF_TRK" else empty end), (if .tn == 0 then "NF_TRK_EVER" else empty end), (if .mod == "none" then "NF_MOD" else empty end), (if .ts == null then "NF_TS" else empty end), (if .pp != true then "NF_PP" else empty end), (if (.mp == null and .cp == null and .tl_cp == null) then "NF_ANYMODEL" else empty end) ]; def band: (if px == null then "na" else ((px*100|floor) as $c | if $c < 80 then "lt80" elif $c < 85 then "80" elif $c < 90 then "85" elif $c < 95 then "90" elif $c < 96 then "95" else "96" end) end); map(. + {nf:flags, bd:band}) as $L | ($L | map(select((.nf|index("NF_ASK")) == null and (.nf|index("NF_TRK")) == null)) | group_by(.cls+"|"+.bd) | map({key:(.[0].cls+"|"+.[0].bd), value:((map(.y)|add)/length)}) | from_entries) as $REF | def cell($rows): ($rows|length) as $n | ($rows|map(select(px != null))) as $p | ($p|length) as $np | ($p|map(.y - px)) as $g | ($p|group_by(.d)|map(map(.y - px)|add)) as $u | ($g|add // 0) as $G | ($p|group_by(.d)|length) as $D | {n:$n, hit:(if $n>0 then ($rows|map(.y)|add)/$n*1000|round/1000 else null end), np:$np, px:(if $np>0 then ($p|map(px)|add)/$np*1000|round/1000 else null end), gap_pp:(if $np>0 then $G/$np*1000|round/10 else null end), se_pp:(if $D>1 then (($p|group_by(.d)|map((map(.y - px)|add) - ((length) * $G/$np))|map(.*.)|add) * $D/($D-1) | sqrt)/$np*1000|round/10 else null end), brier:(if $np>0 then ($p|map((.y - px)*(.y - px))|add)/$np*10000|round/10000 else null end), matched_gap_pp:(($rows|map(select($REF[.cls+"|"+.bd] != null))) as $m | if ($m|length)>0 then ($m|map(.y - $REF[.cls+"|"+.bd])|add)/($m|length)*1000|round/10 else null end), n_matched:($rows|map(select($REF[.cls+"|"+.bd] != null))|length), dates:$D}; ["NF_ASK","NF_FILLROW","NF_BID","NF_TRK","NF_TRK_EVER","NF_MOD","NF_TS","NF_PP","NF_ANYMODEL"] as $FL | {all:cell($L), found_all:cell($L|map(select((.nf - ["NF_PP"]) == []))), by:[ $FL[] as $f | {flag:$f, on:cell($L|map(select(.nf|index($f) != null))), off:cell($L|map(select(.nf|index($f) == null)))} ]}' S/legs465b.jsonl > S/p1_flag_cells.json
```
The `matched_gap_pp` field (same-period class × band reference) is in-sample and is **not** quoted in the report. Pass 2 replaces it with an as-of baseline. `NF_PP` here uses the folded CLA-457 flag. Ignore it.

## Pass 2: walk-forward class baseline (`p2_asof_class_ref.json`)

```
jq -s -c 'def flags: [ (if .a == null then "NF_ASK" else empty end), (if .qc == "NO_FILL_ROW" then "NF_FILLROW" else empty end), (if .qc == "NO_BID" then "NF_BID" else empty end), (if .tpre == 0 then "NF_TRK" else empty end), (if .mod == "none" then "NF_MOD" else empty end), (if .ts == null then "NF_TS" else empty end), (if (.mp == null and .cp == null and .tl_cp == null) then "NF_ANYMODEL" else empty end) ]; map(. + {nf:flags, k:(.sport+"|"+.cls)}) as $L | ["NF_ASK","NF_FILLROW","NF_BID","NF_TRK","NF_MOD","NF_TS","NF_ANYMODEL"] as $FL | [ $FL[] as $f | ($L | map(select(.nf|index($f) != null))) as $on | ($L | map(select(.nf|index($f) == null))) as $off | ($on | map(. as $x | ($off | map(select(.k == $x.k and .d < $x.d))) as $h | if ($h|length) >= 30 then $x + {e:(($h|map(.y)|add)/($h|length))} else empty end)) as $sc | ($sc|length) as $n | ($sc|map(.y - .e)|add // 0) as $G | ($sc|group_by(.d)) as $g | ($g|length) as $D | {flag:$f, on_n:($on|length), scored:$n, obs:($sc|map(.y)|add // 0), exp:($sc|map(.e)|add // 0|.*10|round/10), oe_pp:(if $n>0 then $G/$n*1000|round/10 else null end), se_pp:(if $D>1 then (($g|map((map(.y - .e)|add) - (length*$G/$n))|map(.*.)|add)*$D/($D-1)|sqrt)/$n*1000|round/10 else null end), dates:$D, brier_ref:(if $n>0 then ($sc|map((.y-.e)*(.y-.e))|add)/$n*10000|round/10000 else null end), by_cls:($sc|group_by(.cls)|map({c:.[0].cls, n:length, obs:(map(.y)|add), exp:(map(.e)|add|.*10|round/10)}))} ]' S/legs465b.jsonl > S/p2_asof_class_ref.json
```

## Pass 3: ticket counterfactuals with a random-drop control (`p3_ticket_cf.json`)

```
jq -s -c 'def flags: [ (if .a == null then "NF_ASK" else empty end), (if .qc == "NO_FILL_ROW" then "NF_FILLROW" else empty end), (if .qc == "NO_BID" then "NF_BID" else empty end), (if .tpre == 0 then "NF_TRK" else empty end), (if .mod == "none" then "NF_MOD" else empty end), (if (.mp == null and .cp == null and .tl_cp == null) then "NF_ANYMODEL" else empty end), (if (.f|index("PROT_LT96")) != null then "PROT_LT96" else empty end), (if (.f|index("UNIT_DUP")) != null then "UNIT_DUP" else empty end) ] | . + (if (map(select(. == "NF_ASK" or . == "NF_FILLROW" or . == "NF_BID"))|length) > 0 then ["NF_QUOTE"] else [] end); def rp($n;$m;$k): if $m == 0 then 0 elif $k < $m then 0 else (reduce range(0;$m) as $i (1; . * ($k-$i)/($n-$i))) end; map(. + {nf:flags}) | group_by(.ticket) | map({ticket:.[0].ticket, d:.[0].d, n:length, m:(map(select(.y==0))|length), L:map({y, a, nf})}) as $T | [ ["NF_ASK"],["NF_FILLROW"],["NF_BID"],["NF_QUOTE"],["NF_TRK"],["NF_MOD"],["NF_ANYMODEL"],["PROT_LT96"],["NF_QUOTE","PROT_LT96"],["NF_ANYMODEL","PROT_LT96"],["UNIT_DUP","PROT_LT96"] ] as $RS | [ $RS[] as $R | ["A","B","ALL"][] as $fo | ($T|map(select($fo=="ALL" or ($fo=="A" and .d <= "2026-12-17") or ($fo=="B" and .d >= "2026-12-18")))) as $TT | ($TT | map(. as $t | ($t.L|map(select(any(.nf[]; . as $x | $R|index($x) != null)))) as $D | {n:$t.n, m:$t.m, k:($D|length), dm:($D|map(select(.y==0))|length), dw:($D|map(select(.y==1))|length), dlog:($D|map(select(.a != null)|0 - (.a|log))|add // 0), dnp:($D|map(select(.a==null))|length)} | . + {resc:(.m > 0 and .dm == .m), le1:((.m - .dm) <= 1), rc:rp(.n;.m;.k)})) as $X | {rule:($R|join("+")), fold:$fo, tickets:($X|length), affected:($X|map(select(.k>0))|length), dropped:($X|map(.k)|add), drop_miss:($X|map(.dm)|add), drop_win:($X|map(.dw)|add), dropped_unpriced:($X|map(.dnp)|add), miss_share:((($X|map(.dm)|add) / ([($X|map(.k)|add),1]|max))*1000|round/1000), rescued:($X|map(select(.resc))|length), rescued_random:($X|map(.rc)|add|.*100|round/100), le1_before:($X|map(select(.m <= 1))|length), le1_after:($X|map(select(.le1))|length), mean_logmult_forgone:(($X|map(.dlog)|add)/($X|length)*100|round/100)} ]' S/legs465b.jsonl > S/p3_ticket_cf.json
```
The random control is the hypergeometric probability that k randomly dropped legs include all m misses, ∏_{i<m}(k−i)/(n−i), summed over tickets.

## Pass 4: fills, closes, settlement, tracked vs untracked (`fills465.jsonl`, `tickets465.jsonl`, `p4_settlement_reconcile.json`)

```
jq -c 'select(.event=="close" or .event=="combo_fill" or .event=="accept_fill" or .event=="accept_fill_reconstructed" or (.event==null and has("ts_pt") and (has("row_type")|not) and (has("graded_at")|not))) | (((.ticker // .mve // .market_ticker // "") | tostring | [scan("S2026[A-Z0-9]+")] | first) // null) as $id | select($id != null) | {id:$id, ev:(.event // "null_fill"), tag, cost, contracts, fee, stake:(.stake_allin // .stake // null), yp:(.yes_price // null), pm:(.posted_mult // null), placer:(.placer // null), src:(.source // null | if . == null then null else .[0:60] end), result:(.result // null), revenue:(.revenue // null), untracked:(.untracked_fill // null)}' data/real_kalshi_combos.jsonl > S/fills465.jsonl
cat S/fills465.jsonl R/CLA-456_scripts/settle.jsonl R/CLA-457_scripts/tk457.jsonl | jq -c -n 'reduce inputs as $r ({F:{}, S:{}, T:[]}; if ($r|has("mk")) then .S[($r.mk|split("-")[0])] = $r elif ($r|has("legs")) then .T += [$r] else .F[$r.id] += [$r] end) | .F as $F | .S as $S | .T[] | ($F[.ticket] // []) as $f | ($f|map(select(.ev != "close"))) as $fl | ($f|map(select(.ev == "close"))|first) as $c | ($fl|map(select(.cost != null and .contracts != null and .contracts > 0))|first) as $x | {ticket, d, tag, n, np, miss, stake, games, pp, untracked:(.np == 0), fill_ev:($fl|map(.ev)|unique), placer:($fl|map(.placer)|map(select(. != null))|first), ypx:(if $x then $x.cost/$x.contracts else null end), yp_rec:($fl|map(.yp)|map(select(. != null))|first), pm_rec:($fl|map(.pm)|map(select(. != null))|first), lpa:(if .np == .n then .lpa else null end), closed:($c != null), close_rev:($c.revenue // null), close_result:($c.result // null), s_won:($S[.ticket].won // null), s_rev:($S[.ticket].rev // null)}' > S/tickets465.jsonl
```
**Trap:** `s_won` in `tickets465.jsonl` uses `//` and therefore shows `null` for every losing ticket. The group summary below re-reads `settle.jsonl` with `if $S[.ticket] then $S[.ticket].won else null end`.

Group summary (tracked vs untracked):
```
cat R/CLA-456_scripts/settle.jsonl S/tickets465.jsonl | jq -c -n 'reduce inputs as $r ({S:{}, T:[]}; if ($r|has("mk")) then .S[($r.mk|split("-")[0])] = $r else .T += [$r] end) | .S as $S | .T | map(. + {won_s:(if $S[.ticket] then $S[.ticket].won else null end), rev_s:(if $S[.ticket] then $S[.ticket].rev else null end)}) | map(. + {ret:(if .closed then .close_rev else (.rev_s // 0) end)}) | group_by(.untracked) | map({untracked:.[0].untracked, tickets:length, legs_mean:((map(.n)|add)/length*10|round/10), games_mean:((map(.games)|add)/length*10|round/10), legs_per_game:((map(.n/.games)|add)/length*10|round/10), clean:(map(select(.miss==0))|length), le1:(map(select(.miss<=1))|length), miss_mean:((map(.miss)|add)/length*100|round/100), stake:(map(.stake)|add*100|round/100), returned:(map(.ret)|add*100|round/100), settle_found:(map(select(.won_s != null))|length), settle_won:(map(select(.won_s == true))|length), with_ypx:(map(select(.ypx != null))|length), sum_ypx:(map(select(.ypx != null)|.ypx)|add*1000|round/1000), clean_among_ypx:(map(select(.ypx != null and .miss == 0))|length), sum_prod_ask:(map(select(.lpa != null)|.lpa|exp)|add // 0|.*1000|round/1000), ypx_mult_median:(map(select(.ypx != null)|1/.ypx)|sort|if length>0 then .[length/2|floor]*10|round/10 else null end)})'
```
Golden values: tracked 232 tickets, $446.11 staked, $6.66 returned, 1 clean; untracked 45 tickets, $215.03 staked, $68.32 realized, 3 clean (all sold on Dec 15). Max payouts of the three sold tickets: $31.91 + $14.00 + $96.44 = $142.35. Adding $6.66 gives $149.01, the CLA-269 stage-4 "returned" figure.

## Pass 5: time from placement to tip (`horizon465.jsonl`, `p5_horizon.json`)

```
cat S/trk_rows.jsonl S/legs465b.jsonl | jq -c -n 'def ep: .[0:19] + "Z" | fromdateiso8601; reduce inputs as $r ({T:{}, L:[]}; if ($r|has("src") and has("l")) then (if $r.tip != null and $r.l != null then .T[$r.l] = $r.tip else . end) else .L += [$r] end) | .T as $T | .L[] | ($T[.tk+":"+.sd]) as $tip | select($tip != null and .ts != null and (.ts|test("^2026-12-[0-9][0-9]T"))) | select(($tip[19:]) == "-08:00") | ((($tip|ep) - (.ts|ep))/3600) as $h | {d, ticket, tk, sd, cls, sport, y, a, h:($h*100|round/100), tl_a, tl_t}' > S/horizon465.jsonl
```
Then the cell program in the report's section 6 (saved output `p5_horizon.json`). **jq precedence trap:** `x/3600 as $h | body` parses as `x/(3600 as $h | body)`. Wrap the arithmetic in parentheses.

## Pass 6: Protected Picks status (`fillmeta465.jsonl`, `p6_pp_status.json`)

```
jq -c 'select(.event=="combo_fill" or .event=="accept_fill" or .event=="accept_fill_reconstructed" or (.event==null and has("ts_pt") and (has("row_type")|not) and (has("graded_at")|not))) | (((.ticker // .mve // .market_ticker // "") | tostring | [scan("S2026[A-Z0-9]+")] | first) // null) as $id | select($id != null) | {id:$id, ev:(.event // "null_fill"), tag, sd:(.slate_date // null), ts:(.ts_pt // .ts // null), paper:(.paper // null), pp:(if has("protected_picks") then .protected_picks else "absent" end), stake:(.stake_allin // .stake // .cost // null), nl:(.n_legs // null)}' data/real_kalshi_combos.jsonl > S/fillmeta465.jsonl
cat S/fillmeta465.jsonl R/CLA-457_scripts/tk457.jsonl | jq -c -n 'reduce inputs as $r ({F:{}, T:[]}; if ($r|has("legs")) then .T += [$r] else .F[$r.id] += [$r.pp] end) | .F as $F | .T | map(. + {ppx:(($F[.ticket] // []) as $v | if ($v|index(true)) != null then "true" elif ($v|index(false)) != null then "false" elif ($v|length) == 0 then "no_fill_row" else "not_recorded" end)}) | {all:(group_by(.ppx)|map([.[0].ppx, length, (map(.stake)|add*100|round/100)])), tk457_vs:(group_by([(.pp|tostring), .ppx])|map([(.[0].pp|tostring), .[0].ppx, length]))}' > S/p6_pp_status.json
```
Check: true 45 ($120.92), false 26 ($101.66), not recorded 203 ($435.32), no fill row 3 ($3.24). In `tk457.jsonl`, all 26 `false` tickets read `"absent"`. The Dec 23–26 detail table in the report uses the same `ppx` with `map(select(.d >= "2026-12-23"))` and per-group sums of `n`, `miss`, `em` (priced tickets only), the `*PROT` class share, and the standard-YES leg count.

Panel completeness: `fillmeta465.jsonl` ids with `slate_date` on or before Dec 26 and absent from `tickets465.jsonl` number 36: 28 before Dec 3, 3 with sealed legs and 5 defects. The leg date tokens of the defect fills were read from their fill rows' `legs[].ticker` only.

## Pass 7: Dabble event-id split

```
jq -s -c '[.[] | select(.built)] | {slates:length, rows:(map({date, nc:.n_candidates, nu:.n_event_unknown, hits, exp:.exp_hits}) | map(select(.nu > 0))), known_legs:(map(.legs[]|select((.ev // "") != ""))|{n:length, hit:(map(.y)|add), exp:(map(.p)|add|.*10|round/10)}), unknown_legs:(map(.legs[]|select((.ev // "") == ""))|{n:length, hit:(map(.y)|add), exp:(map(.p)|add|.*10|round/10)})}' R/CLA-269_scripts/shadow_dabble16_replay.jsonl
```
Check: 30 slates; known ids 442 legs, 305 hits, 298.6 expected; missing ids 38 legs, 26 hits, 23.5 expected.

## Runner notes

- `python3 -c "print(1)"` needed approval. Everything above is jq.
- Unbalanced parentheses show up as `INVALID_CHARACTER`. The first pass-3 draft had one extra `)` before `as $D`.
- `[.pp|tostring, .ppx]` parses as `[.pp | (tostring, .ppx)]`. Write `[(.pp|tostring), .ppx]`.
