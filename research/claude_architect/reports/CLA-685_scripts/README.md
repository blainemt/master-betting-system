# CLA-685 scripts (inline jq; python3 refused in this runner)

Report: `../cla-685_walk_forward_validation_follow_through_on_report_cla_657_liv.md`. Research only. I opened no SQLite database, sent no RFQ or order, and read no result for games on or after December 27. Outcomes come from `CLA-645_scripts/e645.jsonl` (ends Dec 26), `CLA-641_scripts/pl_join.jsonl` / `tl_lead.jsonl` (ends Dec 25) and `CLA-177_scripts/tl.jsonl`, filtered to `ld <= 2026-12-26`.

`R` = `/workspace/master-betting/research/claude_architect/reports` and `S` = `R/CLA-685_scripts`. Write both out in full when pasting: the runner refuses shell variables. Every program is one line.

## Files

| File | Rows | What |
|---|---:|---|
| `e685.jsonl` | 32,356 | Slim copy of e645, adding `sd` side, `cls` class, `m0`/`m1` first/last pre-tip mid, `ok0`/`ok1` tight flags (width ≤ 5c, bid ≥ 30c), `lead1`, `h` half (H1 ≤ Dec 14) |
| `pl685.jsonl` | 4,470 | Placed ticket-legs with gate flags `LIVE`, `STALE_DISCOUNT`, `G1_FLOOR`, `NONE` |
| `tickets.jsonl` | 263 | December tickets (stake, `pay` = contracts in dollars, misses, protected-leg count) |
| `tickets_flags.jsonl` | 263 | Tickets joined to leg flags. `keep_frac` = product of the ticket asks on the flagged legs |
| `q1` … `q9` `*.json` | — | Result tables cited in the report |

## Programs

**E0 slim extract**
```
jq -c 'select(.y != null) | ((.a0+.b0)/2) as $m0 | ((.a1+.b1)/2) as $m1 | (.l|split(":")|last) as $sd | {l, s, mk, g, d, y, sd:$sd, cls:(if .s == "ncaab" then ("ncaab_" + .mk + "_" + $sd) else (.s + "_" + $sd) end), a0, b0, a1, b1, m0:$m0, m1:$m1, ok0:((.a0-.b0)<=0.0501 and .b0>=0.30), ok1:((.a1-.b1)<=0.0501 and .b1>=0.30), c0, c1, nq:.n, lead1:((.tip-.t1)/60|floor), h:(if .d <= "2026-12-14" then "H1" else "H2" end)}' R/CLA-645_scripts/e645.jsonl > S/e685.jsonl
```

**Q1 stale-discount buckets, all sports** (`q1_g2_buckets_allsport.json`)
```
jq -s -c 'def r3: .*1000|round/1000; def se(f): (map(f) | add/length) as $mu | (group_by(.g) | map(map(f - $mu) | add | .*.) | add | sqrt) / length; map(select(.ok0 and .m0 >= 0.90 and .m0 <= 0.99) | ((.m0*100)|round) as $f | ((.a1*100)|round) as $ac | . + {bk:(if (.ok1|not) then "4_book_gone" elif $ac <= $f-3 then "3_discount" elif $ac <= $f-1 then "2_within" else "1_pass" end)}) | (group_by([.cls,.bk]) + group_by(.bk) | map(select(length >= 10)) | map({cls:(if (map(.cls)|unique|length)==1 then .[0].cls else "ALL" end), bk:.[0].bk, n:length, games:(map(.g)|unique|length), hit:(map(.y)|add/length|r3), m0:(map(.m0)|add/length|r3), m1:(map(.m1)|add/length|r3), r_m0:(map(.y-.m0)|add/length|r3), se_m0:(se(.y-.m0)|r3), r_m1:(map(.y-.m1)|add/length|r3), se_m1:(se(.y-.m1)|r3), fail90:(map(select(.ok1 and .m1 < 0.90))|length)}))' S/e685.jsonl > S/q1_g2_buckets_allsport.json
```
Check: ALL / 3_discount: n 86, hit 0.826, r_m0 −0.098.

**Q2 walk-forward drift haircut arms** (`q2_wf_drift_haircut.json`). Expanding window, test dates from Dec 10. Arms: (1) linear `m1 + b·drift`; (2) against-only `m1 + b·min(drift, 0)` when drift ≤ −2c; (3) a shrunk discount offset Σe/(n+50) on G2 legs. Ridge terms 0.05 and 0.02.
```
jq -s -c 'def clip: if . < 0.01 then 0.01 elif . > 0.995 then 0.995 else . end; def dz($x): if $x <= -0.02 then $x else 0 end; map(select(.ok0 and .ok1 and .m1 >= 0.85 and .m1 <= 0.99) | . + {dr:(.m1-.m0), e:(.y-.m1)} | . + {disc:((((.a1*100)|round) <= ((.m0*100)|round) - 3))}) | . as $A | ($A|map(.d)|unique|map(select(. >= "2026-12-10"))) as $D | [ $D[] as $d | ($A|map(select(.d < $d))) as $tr | ($A|map(select(.d == $d))) as $te | (($tr|map(.dr*.e)|add)/(($tr|map(.dr*.dr)|add)+0.05)) as $b | (($tr|map(dz(.dr))) as $z | ([$tr[]|dz(.dr)*.e]|add)/(([$tr[]|dz(.dr)*dz(.dr)]|add)+0.02)) as $bn | ($tr|map(select(.disc))) as $trd | (($trd|map(.e)|add // 0)/(($trd|length)+50)) as $od | {d:$d, b:$b, bn:$bn, od:$od, nte:($te|length), ndisc:($te|map(select(.disc))|length), bm:($te|map(.e*.e)|add), b1:($te|map(((.m1 + $b*.dr)|clip) as $p | ($p-.y)*($p-.y))|add), b2:($te|map(((.m1 + $bn*dz(.dr))|clip) as $p | ($p-.y)*($p-.y))|add), b3:($te|map(((.m1 + (if .disc then $od else 0 end))|clip) as $p | ($p-.y)*($p-.y))|add), b0:($te|map((.m0-.y)*(.m0-.y))|add)} ] as $R | ($R|map(.nte)|add) as $N | {ntest:$N, ndates:($R|length), ndisc_test:($R|map(.ndisc)|add), brier_fresh_mid:(($R|map(.bm)|add)/$N), brier_screen_mid:(($R|map(.b0)|add)/$N), brier_linear_drift:(($R|map(.b1)|add)/$N), brier_against_only:(($R|map(.b2)|add)/$N), brier_discount_offset:(($R|map(.b3)|add)/$N), last_b:$R[-1].b, last_bn:$R[-1].bn, last_od:$R[-1].od, per_date:($R|map({d, dm1:((.b1-.bm)*10000|round), dm2:((.b2-.bm)*10000|round), dm3:((.b3-.bm)*10000|round)}))}' S/e685.jsonl > S/q2_wf_drift_haircut.json
```
Date-clustered summary:
```
jq -c '.ntest as $N | .per_date as $P | {N:$N, arms:(["dm1","dm2","dm3"] | map(. as $k | {arm:$k, d_x1e4:(($P|map(.[$k])|add)/$N*100|round/100), se_x1e4:((($P|map(.[$k]*.[$k])|add)|sqrt)/$N*100|round/100), dates_better:($P|map(select(.[$k] < 0))|length), dates_worse:($P|map(select(.[$k] > 0))|length)})), screen_minus_fresh_x1e4:((.brier_screen_mid - .brier_fresh_mid)*1000000|round/100)}' S/q2_wf_drift_haircut.json
```
Check: N 6,427; arms +0.35 / +0.20 / −0.14 ×10⁻⁴.

**Q3 placed-leg flags** (`pl685.jsonl`, `q3_placed_flags.json`)
```
jq -c 'select(.hit != null) | (.lead < 0) as $live | ((.nq // 0) >= 1 and .a != null and .mfirst != null and ($live|not) and (((.a*100)|round) <= ((.mfirst*100)|round) - 3)) as $st | (($live|not) and .a != null and .a >= 0.90 and .mnow != null and (.age // 999) <= 60 and (.wnow // 1) <= 0.0501 and .mnow < 0.90) as $g1 | {tk, m, s, sp, g, d, a, hit, lead, age, mnow, mfirst, prot:(.ser|test("PROT")), live:$live, stale:$st, g1:$g1, flag:(if $live then "LIVE" elif $st then "STALE_DISCOUNT" elif $g1 then "G1_FLOOR" else "NONE" end), h:(if .d <= "2026-12-14" then "H1" else "H2" end)}' R/CLA-641_scripts/pl_join.jsonl > S/pl685.jsonl
```
```
jq -s -c 'def r3: .*1000|round/1000; def se(f): (map(f) | add/length) as $mu | (group_by(.g) | map(map(f - $mu) | add | .*.) | add | sqrt) / length; map(select(.a != null and .a >= 0.85)) | (group_by([.sp,.flag]) + group_by(.flag) + (map(select(.prot)) | group_by(.flag) | map(map(. + {sp:"PROT"})))) | map({sp:(if (map(.sp)|unique|length)==1 then .[0].sp else "ALL" end), flag:.[0].flag, n:length, games:(map(.g)|unique|length), hit:(map(.hit)|add/length|r3), a:(map(.a)|add/length|r3), r_a:(map(.hit-.a)|add/length|r3), se:(se(.hit-.a)|r3), H1:(map(select(.h=="H1"))|if length>0 then {n:length, r:(map(.hit-.a)|add/length|r3)} else null end), H2:(map(select(.h=="H2"))|if length>0 then {n:length, r:(map(.hit-.a)|add/length|r3)} else null end)})' S/pl685.jsonl > S/q3_placed_flags.json
```
`q8_placed_flags_by_side.json` is the same with `group_by([.sp,.sd,.flag])`, n ≥ 10, plus `r_mfirst` and `ev_ratio_drop` = mean ask / hit rate.

**Q4 tickets and policy P&L**
```
jq -c 'select(.ld >= "2026-12-01" and .ld <= "2026-12-26") | {tk, ld, stake, contracts, nl, m, s, o, sp, ser, a}' R/CLA-177_scripts/tl.jsonl | jq -s -c 'group_by(.tk) | map({tk:.[0].tk, d:.[0].ld, stake:.[0].stake, pay:.[0].contracts, nl:.[0].nl, nrow:length, nmiss:(map(select(.o == "miss"))|length), nopen:(map(select(.o != "miss" and .o != "hit"))|length), prot:(map(select(.ser|test("PROT")))|length), sports:(map(.sp)|unique)}) | .[]' > S/tickets.jsonl
```
```
cat S/tickets.jsonl S/pl685.jsonl R/CLA-641_scripts/tl_lead.jsonl | jq -n -c 'reduce inputs as $r ({T:{}, F:{}, L:{}}; if ($r|has("pay")) then .T[$r.tk] = $r elif ($r|has("flag")) then .F[$r.tk + "|" + $r.m + "|" + $r.s] = $r.flag else .L[$r.tk] += [$r] end) | . as $S | $S.T | to_entries | map(.value as $t | ($S.L[$t.tk] // []) as $legs | ($legs | map(. as $x | (if ($x.lead != null and $x.lead < 0) then "LIVE" else ($S.F[$x.tk + "|" + $x.m + "|" + $x.s] // "NONE") end) as $f | $x + {f:$f})) as $L | {tk:$t.tk, d:$t.d, stake:$t.stake, pay:$t.pay, nl:$t.nl, nleg:($L|length), nmiss:$t.nmiss, won:($t.nmiss == 0), nprot:($L|map(select(.prot))|length), nflag:($L|map(select(.f != "NONE"))|length), nlive:($L|map(select(.f == "LIVE"))|length), nstale:($L|map(select(.f == "STALE_DISCOUNT"))|length), ng1:($L|map(select(.f == "G1_FLOOR"))|length), miss_flag:($L|map(select(.hit == 0 and .f != "NONE"))|length), miss_all:($L|map(select(.hit == 0))|length), miss_live:($L|map(select(.hit == 0 and .f == "LIVE"))|length), miss_pg:($L|map(select(.hit == 0 and (.f == "STALE_DISCOUNT" or .f == "G1_FLOOR")))|length), keep_frac:($L|map(select(.f != "NONE") | (.a // 1))|reduce .[] as $p (1; . * $p))}) | .[]' > S/tickets_flags.jsonl
```
Policy P&L program: see `q4_ticket_policy_pnl.json` (the program is the `jq -s -c 'def r2: …'` call recorded in the session; A = as placed; B_G3 = skip tickets whose every leg is in play; B_all = also drop every flagged leg and pay `pay × keep_frac` if the remaining legs all hit).

**Q5 promotion criteria by sport × half** (`q5_promotion_criteria.json`): screened = tight at the first quote with mid0 in [0.90, 0.99]. Action: DROP_BOOK if the last quote is not tight, DROP_REQUOTE if mid1 < 0.90, else KEEP. Discount = the G2 rule. Reports drop share, drop hit, `y − m0` with a game-clustered z, and KEEP calibration and Brier against m1.

**Q6 threshold sweep** (`q6_g2_threshold_sweep.json`): `k = round(100·m0) − round(100·a1)`, legs with k ≥ 1, 2, 3, 4, 5, 6 or 8, by half.

**Q7 KEEP calibration bins** (`q7_keep_calibration_bins.json`): tight at both quotes, m0 ≥ 0.90, m1 in [0.90, 0.99], 2c bins of m1, n ≥ 20.

**Q9 sixteen-pick replay** (`q9_dabble16_allsport.json`): per date, tight last quote, m1 in [0.80, 0.97], best leg per game, top 16 by m1. Variants: A all; B excluding G2 discount legs; C excluding drift ≤ −2c.
