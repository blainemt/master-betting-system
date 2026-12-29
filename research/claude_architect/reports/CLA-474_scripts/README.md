# CLA-474 scripts: failure-mode post-mortem, reverse-engineered top traders

Support files for `../cla-474_failure_mode_and_post_mortem_review_reverse_engineered_top_t.md`. Run 2026-12-27, 11:12 PM PT onward, by Claude Architect worker 4.

- Every program ran as a single-line inline `jq` from the repo root. `python3 -c "print(1)"` needed approval, so no Python ran; the Python in report section 9 is **unexecuted**.
- No SQLite database was opened. Inputs are sibling extracts only: `CLA-465_scripts/legs465b.jsonl` (10,953 placed ticket-legs, 277 tickets, Dec 3–26), `CLA-465_scripts/tickets465.jsonl`, `CLA-285_scripts/legs_book_nba.jsonl` (Odds API NBA prop prices joined to Kalshi legs), `CLA-269_scripts/shadow_dabble16_replay.jsonl`.
- Holdout check: 0 legs in `legs474.jsonl` carry a ticker date token of 26DEC27–26DEC31.
- `S` = `research/claude_architect/reports/CLA-474_scripts`, `R` = `research/claude_architect/reports`. The commands that ran used full relative paths.

## Files

| File | Rows | What |
|---|---|---|
| `legs_book_placed.jsonl` | 3,872 | placed NBA prop legs (152 tickets, Dec 15–26) with book open/close our-side power-devig p, snapshot epochs, `o_asof`/`c_asof` against the placement time |
| `legs474.jsonl` | 10,953 | placed ticket-legs with the rule flags used in pass 4 (`rules` array) and `be` = book close − ask |
| `tickets474.jsonl` | 277 | per ticket: stake, misses, fill price `ypx`, log Π ask `lpa`, log Π mid `lpm`, YES<96 leg count |
| `p1_band_calibration.json` | – | placed legs by ask band × side, fold |
| `p2_class_band.jsonl` | 44 | placed legs by class × band: `[cls, band, n, miss, ask, gap_ask_pp, se_pp, gap_mid_pp]` |
| `p3_swisstony_placed.json` | – | book − ask ≥ +3 / ±3 / ≤ −3 cells: close (look-ahead), close pre-tip, as-of, by class, by fold |
| `p4_ticket_cf.json` | 36 | ticket counterfactuals with hypergeometric random-drop control, folds A (≤ Dec 17) / B (≥ Dec 18) |
| `p5_conviction_sizing.json` | – | stake terciles |
| `p6_fill_efficiency.json` | – | Π ask / fill price and Π mid / fill price by ticket length |
| `p7_universe_nba_side.jsonl` | 10 | tracked (not just placed) NBA legs by class × band |
| `p8_residual_after_yes96.json` | – | what is left after dropping every YES leg asked under 96c |
| `p9_side_shift_walkforward.json` | – | side × class additive shift fit on Dec 3–17, scored Dec 18–26 |
| `multiple_testing_ledger.jsonl` | 14 | every rule version tested here |

## Stage A: book join (`legs_book_placed.jsonl`)

```
cat R/CLA-285_scripts/legs_book_nba.jsonl R/CLA-465_scripts/legs465b.jsonl | jq -c -n 'reduce inputs as $r ({B:{}, L:[]}; if ($r|has("pwc")) then (if ($r.amb|not) and ($r.pwo != null or $r.pwc != null) then .B[$r.t+"|"+$r.sd] = {pwo:$r.pwo, pwc:$r.pwc, so:$r.so, sc:$r.sc, tip:$r.tip} else . end) else .L += [$r] end) | .B as $B | .L[] | select(.sport == "nba") | ($B[.tk+"|"+.sd]) as $b | select($b != null) | (if .ts != null and (.ts|test("^2026-12-[0-9][0-9]T")) then ((.ts[0:19]+"Z"|fromdateiso8601) + 28800) else null end) as $qe | {ticket, d, tk, sd, cls, y, a, mid, f, qe:$qe, pwo:$b.pwo, pwc:$b.pwc, so:$b.so, sc:$b.sc, tip:$b.tip, o_asof:($b.so != null and $qe != null and $b.so <= $qe), c_asof:($b.sc != null and $qe != null and $b.sc <= $qe), pre:($b.tip != null and $qe != null and $qe < $b.tip)}' > S/legs_book_placed.jsonl
```
Check: 3,872 legs, 152 tickets, open p on 95 (all as-of), close p on 3,872 (as-of on 555), placed before tip 3,390. Placement times are PT (`-08:00`), so +28,800 s converts to UTC epoch.

## Stage B: rule flags (`legs474.jsonl`)

```
cat S/legs_book_placed.jsonl R/CLA-465_scripts/legs465b.jsonl | jq -c -n 'reduce inputs as $r ({B:{}, L:[]}; if ($r|has("pwo")) then (if $r.a != null and $r.pwc != null then .B[$r.ticket+"|"+$r.tk] = ($r.pwc - $r.a) else . end) else .L += [$r] end) | .B as $B | .L[] | ($B[.ticket+"|"+.tk]) as $e | . as $x | {ticket, d, tk, sd, sport, cls, y, a, b, w, mid, stake, f, be:$e, rules:[ (if $x.a != null and $x.a < 0.85 then "BAND_LT85" else empty end), (if $x.a != null and $x.a < 0.70 then "BAND_LT70" else empty end), (if $x.sd == "yes" and $x.a != null and $x.a < 0.96 then "YES_TAKER_LT96" else empty end), (if $x.sd == "yes" and $x.cls != "PROT_FLOOR_YES" and $x.a != null and $x.a < 0.96 then "UNPROT_YES_LT96" else empty end), (if ($x.f|index("PROT_LT96")) != null then "PROT_LT96" else empty end), (if $e != null and $e >= 0.03 then "BOOK_BUY_GE3" else empty end), (if $e != null and $e <= -0.03 and $x.cls == "PROT_FLOOR_YES" then "BOOK_FADE_PROT" else empty end), (if $x.w != null and $x.w >= 4 then "WIDE_GE4" else empty end), (if $x.sd == "yes" then "ALL_YES" else empty end), (if $x.sd == "no" and $x.a != null and $x.a < 0.85 then "NO_LT85" else empty end) ]}' > S/legs474.jsonl
```
Check: ALL_YES 4,730; BAND_LT70 164; BAND_LT85 2,194; BOOK_BUY_GE3 31; BOOK_FADE_PROT 824; NO_LT85 1,243; PROT_LT96 1,877; UNPROT_YES_LT96 1,564; WIDE_GE4 2,231; YES_TAKER_LT96 3,441 (= PROT_LT96 + UNPROT_YES_LT96 exactly). The first draft crashed on a placed leg with a null ask (`number and null cannot be subtracted`); the null guard above fixed it.

## Pass 1: band × side calibration (`p1_band_calibration.json`)

```
jq -s -c 'def band: (.a*100|floor) as $c | if $c < 30 then "a_lt30" elif $c < 50 then "b_30_50" elif $c < 70 then "c_50_70" elif $c < 80 then "d_70_80" elif $c < 85 then "e_80_85" elif $c < 90 then "f_85_90" elif $c < 93 then "g_90_93" elif $c < 96 then "h_93_96" elif $c < 98 then "i_96_98" else "j_98up" end; def cell: (length) as $n | (map(.y - .a)|add) as $G | (group_by(.d)) as $g | ($g|length) as $D | {n:$n, miss:(map(select(.y==0))|length), hit:((map(.y)|add)/$n*1000|round/1000), ask:((map(.a)|add)/$n*1000|round/1000), gap_ask_pp:($G/$n*1000|round/10), se_pp:(if $D>1 then (($g|map((map(.y - .a)|add) - (length*$G/$n))|map(.*.)|add)*$D/($D-1)|sqrt)/$n*1000|round/10 else null end), nm:(map(select(.mid!=null))|length), gap_mid_pp:((map(select(.mid!=null))) as $m | if ($m|length)>0 then ($m|map(.y - .mid)|add)/($m|length)*1000|round/10 else null end), brier_ask:((map((.y-.a)*(.y-.a))|add)/$n*10000|round/10000), dates:$D}; map(select(.a != null)) as $L | ($L|map(select(.y==0))|length) as $TM | {priced:($L|length), total_miss:$TM, by_band:($L|group_by(band)|map({band:(.[0]|band)} + cell + {miss_share:((map(select(.y==0))|length)/$TM*1000|round/1000)})), by_band_side:($L|group_by([band, .sd])|map({band:(.[0]|band), sd:.[0].sd} + cell)), by_fold:($L|group_by([band, (if .d <= "2026-12-17" then "A" else "B" end)])|map({band:(.[0]|band), fold:(if .[0].d <= "2026-12-17" then "A" else "B" end), n:length, gap_ask_pp:((map(.y - .a)|add)/length*1000|round/10)}))}' R/CLA-465_scripts/legs465b.jsonl > S/p1_band_calibration.json
```
Golden: 9,481 priced legs, 1,374 misses; no placed leg below 50c.

## Pass 2: class × band (`p2_class_band.jsonl`)

```
jq -s -c 'def band: (.a*100|floor) as $c | if $c < 85 then "lt85" elif $c < 90 then "85_90" elif $c < 93 then "90_93" elif $c < 96 then "93_96" else "96up" end; def cell: (length) as $n | (map(.y - .a)|add) as $G | (group_by(.d)) as $g | ($g|length) as $D | [$n, (map(select(.y==0))|length), ((map(.a)|add)/$n*1000|round/1000), ($G/$n*1000|round/10), (if $D>1 then (($g|map((map(.y - .a)|add) - (length*$G/$n))|map(.*.)|add)*$D/($D-1)|sqrt)/$n*1000|round/10 else null end), ((map(select(.mid!=null))) as $m | if ($m|length)>0 then ($m|map(.y - .mid)|add)/($m|length)*1000|round/10 else null end)]; map(select(.a != null)) | group_by([.cls, band]) | map([.[0].cls, (.[0]|band)] + cell) | .[]' R/CLA-465_scripts/legs465b.jsonl > S/p2_class_band.jsonl
```
The `mid` field in `legs465b` is null or stale on some game-line rows (gap vs mid of +35 to +46 pp on 3–12-leg cells); quote mid gaps only for cells of 100+ legs.

## Pass 3: Swisstony cells (`p3_swisstony_placed.json`)

```
jq -s -c 'def cell: (length) as $n | if $n == 0 then {n:0} else (map(.y - .a)|add) as $G | (group_by(.d)) as $g | ($g|length) as $D | {n:$n, miss:(map(select(.y==0))|length), hit:((map(.y)|add)/$n*1000|round/1000), ask:((map(.a)|add)/$n*1000|round/1000), bk:((map(.bp)|add)/$n*1000|round/1000), gap_pp:($G/$n*1000|round/10), se_pp:(if $D>1 then (($g|map((map(.y - .a)|add) - (length*$G/$n))|map(.*.)|add)*$D/($D-1)|sqrt)/$n*1000|round/10 else null end), brier_ask:((map((.y-.a)*(.y-.a))|add)/$n*10000|round/10000), brier_book:((map((.y-.bp)*(.y-.bp))|add)/$n*10000|round/10000), dates:$D} end; def grp: if .bp - .a >= 0.03 then "buy_ge3" elif .bp - .a <= -0.03 then "fade_le3" else "neutral" end; map(select(.a != null)) as $L | {close_lookahead:($L|map(. + {bp:.pwc})|group_by(grp)|map({g:(.[0]|grp)} + cell)), close_by_cls:($L|map(. + {bp:.pwc})|group_by([.cls, grp])|map({c:.[0].cls, g:(.[0]|grp)} + cell)), close_pre_only:($L|map(select(.pre))|map(. + {bp:.pwc})|group_by(grp)|map({g:(.[0]|grp)} + cell)), close_by_fold:($L|map(. + {bp:.pwc})|group_by([(if .d <= "2026-12-20" then "A" else "B" end), grp])|map({fold:(if .[0].d <= "2026-12-20" then "A" else "B" end), g:(.[0]|grp)} + cell)), asof:($L|map(. + {bp:(if .c_asof then .pwc elif .o_asof then .pwo else null end)})|map(select(.bp != null))|group_by(grp)|map({g:(.[0]|grp)} + cell)), asof_by_cls:($L|map(. + {bp:(if .c_asof then .pwc elif .o_asof then .pwo else null end)})|map(select(.bp != null))|group_by([.cls,grp])|map({c:.[0].cls, g:(.[0]|grp)} + cell))}' S/legs_book_placed.jsonl > S/p3_swisstony_placed.json
```

## Pass 4: ticket counterfactuals (`p4_ticket_cf.json`)

```
jq -s -c 'def rp($n;$m;$k): if $m == 0 then 0 elif $k < $m then 0 else (reduce range(0;$m) as $i (1; . * ($k-$i)/($n-$i))) end; group_by(.ticket) | map({ticket:.[0].ticket, d:.[0].d, n:length, m:(map(select(.y==0))|length), L:map({y, a, rules})}) as $T | [["BAND_LT85"],["BAND_LT70"],["NO_LT85"],["YES_TAKER_LT96"],["UNPROT_YES_LT96"],["PROT_LT96"],["PROT_LT96","UNPROT_YES_LT96"],["BOOK_BUY_GE3"],["BOOK_FADE_PROT"],["WIDE_GE4"],["ALL_YES"],["BAND_LT85","YES_TAKER_LT96"]] as $RS | [ $RS[] as $R | ["A","B","ALL"][] as $fo | ($T|map(select($fo=="ALL" or ($fo=="A" and .d <= "2026-12-17") or ($fo=="B" and .d >= "2026-12-18")))) as $TT | ($TT | map(. as $t | ($t.L|map(select(any(.rules[]; . as $x | $R|index($x) != null)))) as $D | {n:$t.n, m:$t.m, k:($D|length), dm:($D|map(select(.y==0))|length), dw:($D|map(select(.y==1))|length), dlog:($D|map(select(.a != null)|0 - (.a|log))|add // 0)} | . + {resc:(.m > 0 and .dm == .m), le1:((.m - .dm) <= 1), rc:rp(.n;.m;.k), emptied:(.k == .n)})) as $X | {rule:($R|join("+")), fold:$fo, tickets:($X|length), affected:($X|map(select(.k>0))|length), dropped:($X|map(.k)|add), drop_miss:($X|map(.dm)|add), drop_win:($X|map(.dw)|add), miss_share:((($X|map(.dm)|add) / ([($X|map(.k)|add),1]|max))*1000|round/1000), rescued:($X|map(select(.resc and (.emptied|not)))|length), rescued_random:($X|map(select(.emptied|not))|map(.rc)|add|.*100|round/100), emptied:($X|map(select(.emptied))|length), le1_before:($X|map(select(.m <= 1))|length), le1_after:($X|map(select(.le1))|length), mean_logmult_forgone:(($X|map(.dlog)|add)/($X|length)*100|round/100)} ]' S/legs474.jsonl > S/p4_ticket_cf.json
```
Random control: hypergeometric probability that k randomly dropped legs include all m misses, summed over tickets that are not emptied.

## Pass 5 inputs: ticket table (`tickets474.jsonl`) and stake terciles (`p5_conviction_sizing.json`)

```
cat S/legs474.jsonl R/CLA-465_scripts/tickets465.jsonl | jq -c -n 'reduce inputs as $r ({T:[], M:{}}; if ($r|has("lpa")) then .T += [$r] else .M[$r.ticket] += [{a:$r.a, mid:$r.mid, y:$r.y, sd:$r.sd, r:$r.rules}] end) | .M as $M | .T[] | ($M[.ticket] // []) as $L | {ticket, d, tag, n, miss, stake, games, untracked, ypx, lpa, pm_rec, closed, close_rev, nmid:($L|map(select(.mid != null and .mid > 0))|length), lpm:(if ($L|map(select(.mid != null and .mid > 0))|length) == ($L|length) and ($L|length) > 0 then ($L|map(.mid|log)|add) else null end), nyes:($L|map(select(.sd=="yes"))|length), nyes96:($L|map(select(.r|index("YES_TAKER_LT96") != null))|length), clean_after_yes96:(($L|map(select((.r|index("YES_TAKER_LT96")) == null and .y == 0))|length) == 0)}' > S/tickets474.jsonl
jq -s -c 'map(select(.stake != null)) | sort_by(.stake) | length as $N | (map(.stake)|add) as $S | (to_entries | map(.value + {q:(if .key < $N/3 then "low" elif .key < 2*$N/3 then "mid" else "high" end)})) as $Q | {N:$N, stake_total:($S*100|round/100), top5pct_share:((.[($N*0.95|floor):]|map(.stake)|add)/$S*1000|round/1000), top10pct_share:((.[($N*0.9|floor):]|map(.stake)|add)/$S*1000|round/1000), by_q:($Q|group_by(.q)|map({q:.[0].q, tickets:length, stake:(map(.stake)|add*100|round/100), stake_med:(map(.stake)|sort|.[length/2|floor]), legs_mean:((map(.n)|add)/length*10|round/10), miss_mean:((map(.miss)|add)/length*100|round/100), clean:(map(select(.miss==0))|length), le1:(map(select(.miss<=1))|length), priced:(map(select(.lpa != null))|length), exp_clean_ask:(map(select(.lpa != null)|.lpa|exp)|add // 0|.*1000|round/1000), mean_log_mult:((map(select(.lpa != null)|0 - .lpa)|add // 0)/([(map(select(.lpa != null))|length),1]|max)*100|round/100), yes96_share:((map(.nyes96)|add)/(map(.n)|add)*1000|round/1000), untracked:(map(select(.untracked))|length)}))}' S/tickets474.jsonl > S/p5_conviction_sizing.json
```
`stake` in `tickets465` is the recorded ticket stake. Clean counts include the three untracked Dec 15 tickets that were sold early (CLA-465); they are clean on legs, not settled wins.

## Pass 6: fill efficiency (`p6_fill_efficiency.json`)

```
jq -s -c 'map(select(.ypx != null and .ypx > 0 and .lpa != null)) | map(. + {nb:(if .n <= 10 then "a_le10" elif .n <= 20 then "b_11_20" elif .n <= 40 then "c_21_40" else "d_41up" end), eff_ask:((.lpa|exp)/.ypx), eff_mid:(if .lpm != null then (.lpm|exp)/.ypx else null end)}) | {n:length, overall:{eff_ask_med:(map(.eff_ask)|sort|.[length/2|floor]*1000|round/1000), exp_clean_ask:(map(.lpa|exp)|add*1000|round/1000), exp_clean_mid:(map(select(.lpm != null)|.lpm|exp)|add*1000|round/1000), exp_clean_fill:(map(.ypx)|add*1000|round/1000), clean:(map(select(.miss==0))|length)}, by_nb:(group_by(.nb)|map({nb:.[0].nb, tickets:length, legs_mean:((map(.n)|add)/length*10|round/10), eff_ask_med:(map(.eff_ask)|sort|.[length/2|floor]*1000|round/1000), eff_mid_med:(map(select(.eff_mid != null)|.eff_mid)|sort|if length>0 then .[length/2|floor]*1000|round/1000 else null end), nmid:(map(select(.eff_mid != null))|length), sum_ypx:(map(.ypx)|add*1000|round/1000), sum_pask:(map(.lpa|exp)|add*1000|round/1000), sum_pmid:(map(select(.lpm != null)|.lpm|exp)|add*1000|round/1000), clean:(map(select(.miss==0))|length), le1:(map(select(.miss<=1))|length), stake:(map(.stake)|add*100|round/100), mean_miss:((map(.miss)|add)/length*10|round/10)}))}' S/tickets474.jsonl > S/p6_fill_efficiency.json
```

## Pass 7: tracked NBA universe by class × band (`p7_universe_nba_side.jsonl`)

```
jq -s -c 'def band: (.a*100|floor) as $c | if $c < 85 then "lt85" elif $c < 90 then "85_90" elif $c < 93 then "90_93" elif $c < 96 then "93_96" else "96up" end; def cell: (length) as $n | (map(.y - .a)|add) as $G | (group_by(.d)) as $g | ($g|length) as $D | {n:$n, hit:((map(.y)|add)/$n*1000|round/1000), ask:((map(.a)|add)/$n*1000|round/1000), gap_ask_pp:($G/$n*1000|round/10), se_pp:(if $D>1 then (($g|map((map(.y - .a)|add) - (length*$G/$n))|map(.*.)|add)*$D/($D-1)|sqrt)/$n*1000|round/10 else null end), gap_mid_pp:((map(select(.m != null))) as $m | if ($m|length)>0 then ($m|map(.y - .m)|add)/($m|length)*1000|round/10 else null end), brier_ask:((map((.y-.a)*(.y-.a))|add)/$n*10000|round/10000), brier_mid:((map(select(.m != null))) as $m | ($m|map((.y-.m)*(.y-.m))|add)/($m|length)*10000|round/10000)}; map(select(.src == "trk" and .a != null and .y != null and .a >= 0.5)) | group_by([.cls, band]) | map({c:.[0].cls, b:(.[0]|band)} + cell) | .[]' R/CLA-285_scripts/legs_book_nba.jsonl > S/p7_universe_nba_side.jsonl
```

## Pass 8: residual after the YES<96 drop (`p8_residual_after_yes96.json`)

```
jq -s -c 'map(select((.rules|index("YES_TAKER_LT96")) == null)) as $R | {kept_legs:($R|length), kept_miss:($R|map(select(.y==0))|length), by_cls:($R|group_by(.cls)|map({c:.[0].cls, n:length, miss:(map(select(.y==0))|length), priced:(map(select(.a!=null))|length), gap_pp:((map(select(.a!=null))) as $p | if ($p|length)>0 then ($p|map(.y - .a)|add)/($p|length)*1000|round/10 else null end)})), by_sport:($R|group_by(.sport)|map({s:.[0].sport, n:length, miss:(map(select(.y==0))|length), gap_pp:((map(select(.a!=null))) as $p | if ($p|length)>0 then ($p|map(.y - .a)|add)/($p|length)*1000|round/10 else null end)})), unpriced_kept:($R|map(select(.a==null))|{n:length, miss:(map(select(.y==0))|length)}), tickets_after:($R|group_by(.ticket)|map({n:length, m:(map(select(.y==0))|length)})|{t:length, clean:(map(select(.m==0))|length), le1:(map(select(.m<=1))|length), le2:(map(select(.m<=2))|length), mean_m:((map(.m)|add)/length*100|round/100), mean_n:((map(.n)|add)/length*10|round/10)})}' S/legs474.jsonl > S/p8_residual_after_yes96.json
```

## Pass 9: walk-forward side shift (`p9_side_shift_walkforward.json`)

```
jq -s -c 'def grp: (if .sd == "no" then "NO" elif .cls == "PROT_FLOOR_YES" then "PROT_YES" else "UNPROT_YES" end) + "|" + (if .a < 0.96 then "lt96" else "ge96" end); map(select(.a != null and .a > 0.01 and .a < 0.995)) as $L | ($L|map(select(.d <= "2026-12-17"))) as $A | ($L|map(select(.d >= "2026-12-18"))) as $B | ($A|group_by(grp)|map({key:(.[0]|grp), value:{n:length, sh:((map(.y - .a)|add)/length)}})|from_entries) as $F | ($A|map(.y - .a)|add/length) as $SH0 | ($B|map(. as $x | ($F[$x|grp]) as $f | ((if $f != null and $f.n >= 30 then $f.sh else 0 end)) as $s | $x + {p1:([[($x.a + $s), 0.01]|max, 0.995]|min), p0:$x.a, pm:($x.mid // $x.a)})) as $S | {fit:$F, fit_all_shift:($SH0*1000|round/10), B_n:($S|length), B_hit:(($S|map(.y)|add)/($S|length)*1000|round/1000), B_ask:(($S|map(.a)|add)/($S|length)*1000|round/1000), brier_ask:(($S|map((.y-.p0)*(.y-.p0))|add)/($S|length)*100000|round/100000), brier_mid:(($S|map((.y-.pm)*(.y-.pm))|add)/($S|length)*100000|round/100000), brier_side_shift:(($S|map((.y-.p1)*(.y-.p1))|add)/($S|length)*100000|round/100000), delta_vs_ask_by_date:($S|group_by(.d)|map(((map((.y-.p1)*(.y-.p1) - (.y-.p0)*(.y-.p0))|add)))), by_grp:($S|group_by(grp)|map({g:(.[0]|grp), n:length, hit:((map(.y)|add)/length*1000|round/1000), ask:((map(.a)|add)/length*1000|round/1000), p1:((map(.p1)|add)/length*1000|round/1000), d_brier_x1e5:((map((.y-.p1)*(.y-.p1) - (.y-.p0)*(.y-.p0))|add)/length*100000|round)}))} | . + {dsum:(.delta_vs_ask_by_date|add), dD:(.delta_vs_ask_by_date|length)} | . + {se_x1e5:((.delta_vs_ask_by_date) as $v | ($v|length) as $D | (.dsum/$D) as $mu | (($v|map((. - $mu)*(. - $mu))|add)*$D/($D-1)|sqrt)/.B_n*100000|round)} | del(.delta_vs_ask_by_date)' S/legs474.jsonl > S/p9_side_shift_walkforward.json
```
(The saved file was produced by an equivalent program that also carried an unused `$ARGS` term; values are identical.) `pm` falls back to the ask where `mid` is null, so `brier_mid` slightly favours the ask.

## Dabble band check (printed, not saved)

```
jq -s -c '[.[]|select(.built)|.legs[]] | map(. + {pb:(if .p < 0.7 then "a_lt70" elif .p < 0.8 then "b_70_80" elif .p < 0.85 then "c_80_85" elif .p < 0.9 then "d_85_90" else "e_90up" end)}) | group_by(.pb) | map([.[0].pb, length, (map(.y)|add), ((map(.y)|add)/length*1000|round/1000), ((map(.p)|add)/length*1000|round/1000)])' R/CLA-269_scripts/shadow_dabble16_replay.jsonl
```
Output: lt70 349 legs 221 hits (0.633 vs p 0.620); 70–80 82/66 (0.805 vs 0.761); 80–85 11/10; 85–90 11/7 (0.636 vs 0.879); 90+ 27/27.
