# CLA-842 scripts

Every program below was run inline (single-line jq) from `/workspace/master-betting` on 2026-12-30 between 01:00 and 01:12 PT. `python3` is not runnable in this runner, so `cla842_postmortem_audit.py` is unexecuted. Its tests are constructed fixtures, desk-checked against these programs.

Sealed-data rule: every placed-leg program filters on `date < 2026-12-27` and on tickers not matching `26DEC2[789]|26DEC3`. Ticket-level programs also drop the three tickets that carry sealed legs (`XKABV3R2D`, `CB3VL4OFU`, `4Y2WL4CGT`). Never `grep` a combo id in `legs_all.jsonl` without that jq filter: one raw grep in this session printed a sealed leg row (disclosed in the report).

## Inputs

- `j842.jsonl`: built by an earlier, interrupted attempt of this brief. It holds 19,888 tight tracker legs (fields `l s cls d g f m a w y base ent k sd stem pl r1 r2 ntk`); `m` is the last tight mid, `pl` the placed flag. Dec 3–26; NBA, NHL, NCAAB.
- `../CLA-785_scripts/e785.jsonl`, `t785_tagged_legs.jsonl`, `tk785_tickets.jsonl`.

## S1. Leg flags (`e842_legs.jsonl`)

```
cat CLA-785_scripts/t785_tagged_legs.jsonl CLA-785_scripts/e785.jsonl | jq -n -c 'reduce inputs as $r ({t:{}, out:[]}; if ($r|has("rk")) then .t[$r.d + "|" + $r.lg] = {r1:$r.r1, r2:$r.r2, rk:$r.rk, ntk:$r.ntk, nt:$r.nt} else .out += [$r] end) | .t as $T | .out[] | . as $e | ($T[$e.d + "|" + $e.lg] // {}) as $f | {c, d, f, sp, cls, kind, prot, a, y, lg, ev, ent, stem, k, sd, r1:($f.r1 // false), r2:($f.r2 // false), rk:$f.rk, ntk:$f.ntk, nt:$f.nt} | . + {b_prot96:(.cls == "prot_yes" and .a < 0.96), b_unprot:(.cls == "yes_unprot"), b_cbb:(.sp == "cbb"), b_r1:.r1} | . + {bad:(.b_prot96 or .b_unprot or .b_cbb or .b_r1)}' > CLA-842_scripts/e842_legs.jsonl
```
Golden values: 9,790 rows, all joined. Flagged rows: 4,659 (prot96 1,777; unprot 1,187; cbb 1,173; r1 1,010; the reasons overlap).

## S2. Rule cells (`c3_rule_gaps.jsonl`)

```
jq -s -c 'def r(x): (((x) // 0)*1000|round)/10; def cell: (length) as $n | (map(.y - .a)|add/$n) as $g | (group_by(.ev) | map((map(.y - .a)|add) - ($g*length)) | map(.*.) | add) as $v | {n:$n, ev:(map(.ev)|unique|length), hit:r(map(.y)|add/$n), ask:r(map(.a)|add/$n), gap:r($g), se:r(($v|sqrt)/$n), brier:((map((.y - .a)*(.y - .a))|add/$n)*10000|round/10000)}; . as $A | [{rule:"prot_under_96", f:(map(select(.b_prot96)))}, {rule:"prot_96plus", f:(map(select(.cls=="prot_yes" and .a >= 0.96)))}, {rule:"unprot_yes", f:(map(select(.b_unprot)))}, {rule:"ncaab", f:(map(select(.b_cbb)))}, {rule:"r1_tighter_only", f:(map(select(.b_r1 and (.b_prot96|not) and (.b_unprot|not) and (.b_cbb|not))))}, {rule:"clean", f:(map(select(.bad|not)))}] | map(.rule as $u | .f as $F | {rule:$u, all:($F|cell), folds:($F|group_by(.f)|map({f:.[0].f} + cell))}) | .[]' CLA-842_scripts/e842_legs.jsonl
```
Golden values: prot_under_96 gap −6.5 (SE 1.7); clean +0.1 (1.0).

## S3. Settlement-true ticket arms (`c5_ticket_counterfactual_settled.json`, the reference)

The cash-out NTDGYIK6W is forced to `won:false` (it had 4 graded misses). FI7VAYTV7 (cash-out, all legs hit) stays won.

```
cat CLA-842_scripts/j842.jsonl CLA-785_scripts/tk785_tickets.jsonl CLA-842_scripts/e842_legs.jsonl | jq -n -c 'def ab: ((((.a*100)|round)/2)|floor)*2; def prod: reduce .[] as $x (1; . * $x); def r(x): (((x) // 0)*1000|round)/1000; ["XKABV3R2D","CB3VL4OFU","4Y2WL4CGT"] as $SEAL | reduce inputs as $r ({P:[], W:{}, L:[]}; if ($r|has("pl")) then (if ($r.s != "ncaab" and $r.pl == false and ($r.cls == "no_ceiling" or ($r.cls == "yes_floor" and $r.m >= 0.96))) then .P += [{d:$r.d, b:($r|ab), y:$r.y}] else . end) elif ($r|has("stems")) then .W[$r.c] = ($r.won and ($r.c|endswith("NTDGYIK6W")|not)) else .L += [$r] end) | .P as $P | .W as $W | .L | map(select((.c[-9:]) as $s | ($SEAL|index($s)) == null)) | (map(.d)|unique) as $D | (reduce $D[] as $d ({}; .[$d] = ($P | map(select(.d < $d)) | group_by(.b) | map(select(length >= 30) | {key:(.[0].b|tostring), value:(map(.y)|add/length)}) | from_entries))) as $WF | group_by(.c) | map(. as $T | ($W[$T[0].c]) as $won | ($WF[$T[0].d]) as $H | def sw(cond): ($T|map(select(cond)|($H[(.|ab|tostring)] // .a))|prod); def kp(cond): (if $won then 1 else ($T|map(select(cond|not)|.y)|prod) end); {d:$T[0].d, f:$T[0].f, won:$won, pa:($T|map(.a)|prod), pac:($T|map(select(.bad|not)|.a)|prod), cwon:($won or ($T|map(select(.bad|not))|all(.y==1))), sw_all:(kp(.bad)*sw(.bad)), sw_prot:(kp(.b_prot96)*sw(.b_prot96)), sw_unprot:(kp(.b_unprot)*sw(.b_unprot)), sw_cbb:(kp(.b_cbb)*sw(.b_cbb)), sw_r1:(kp(.b_r1)*sw(.b_r1)), nl:($T|length), nbad:($T|map(select(.bad))|length)}) | . as $K | def summ: {n:length, won:(map(select(.won))|length), exp_pa:r(map(.pa)|add), sw_all:r(map(.sw_all)|add), sw_prot:r(map(.sw_prot)|add), sw_unprot:r(map(.sw_unprot)|add), sw_cbb:r(map(.sw_cbb)|add), sw_r1:r(map(.sw_r1)|add), drop_won:(map(select(.cwon))|length), drop_exp:r(map(.pac)|add), pay_actual:r(map(select(.won)|1/.pa)|add), pay_swap:r(map(.sw_all/.pa)|add), pay_drop:r(map(select(.cwon)|1/.pac)|add), mean_legs:r(map(.nl)|add/length), mean_clean_legs:r(map(.nl - .nbad)|add/length)}; {all:($K|summ), no_dec25:($K|map(select(.d != "2026-12-25"))|summ), byfold:($K|group_by(.f)|map({f:.[0].f} + summ))}'
```
Golden values: n 251, won 5, exp_pa 8.098, sw_all 9.246 (walk-forward table `$WF`), sw_prot 8.204, drop_won 64, drop_exp 57.49, pay_actual 422.539.

`c5b_pooled_table_settled.json` is the same program with the pooled table: build `.h[band]` counts from every passed allowed leg, as in `c1b`, and use `$H` in place of `$WF[date]`. Golden values: sw_all 9.297, sw_prot 8.231, without Dec 25 5.213.

Desk-check note: the earlier files `c1b` (pooled, 9.395) and `c4.wf` (walk-forward, 9.341) predate the NTDGYIK6W cash-out fix. The report's ticket table therefore uses `c5`/`c5b` only.

## S4. Supply and the walk-forward swap (`c4_supply_and_wf_swap.json`)

Same inputs as S3, before the NTDGYIK6W fix. It adds `supply` (unique flagged legs per date and band against passed legs in the same date and band) and `wf` (walk-forward table only). The program is the S3 program with `$SUP` built as `$P|group_by(.d)|map({key:.[0].d, value:(group_by(.b)|map({key:(.[0].b|tostring), value:length})|from_entries)})|from_entries`, and `short = sum(max(0, need − supply))` per date. Golden values: need 2,408, short 713.

## S5. Placed vs passed matched cells (`c6_placed_vs_passed.json`)

```
jq -s -c 'def r(x): (((x) // 0)*1000|round)/10; def bd: (if .m >= 0.96 then 96 elif .m >= 0.93 then 93 elif .m >= 0.90 then 90 elif .m >= 0.85 then 85 else 0 end); map(select(.m >= 0.85) | . + {b:bd, ck:(.d + "|" + .s + "|" + .cls + "|" + (bd|tostring))}) | (map(select(.pl|not)) | group_by(.ck) | map({key:.[0].ck, value:{n:length, e:(map(.y - .m)|add/length)}}) | from_entries) as $C | map(select(.pl and ($C[.ck].n // 0) >= 10) | . + {dd:((.y - .m) - $C[.ck].e)}) | def cell: (length) as $n | (map(.dd)|add/$n) as $g | (group_by(.g)|map((map(.dd)|add) - $g*length)|map(.*.)|add) as $v | {n:$n, games:(map(.g)|unique|length), placed_gap:r(map(.y - .m)|add/$n), diff:r($g), se:r(($v|sqrt)/$n)}; {all_noncbb:(map(select(.s != "ncaab"))|cell), ncaab:(map(select(.s == "ncaab"))|cell), by:(map(select(.s != "ncaab"))|group_by([.s,.cls])|map({s:.[0].s, cls:.[0].cls} + cell)), folds:(map(select(.s != "ncaab"))|group_by(.f)|map({f:.[0].f} + cell)), bands:(map(select(.s != "ncaab"))|group_by(.b)|map({b:.[0].b} + cell))}' CLA-842_scripts/j842.jsonl
```

## S6. Stem share cells (printed, not saved)

```
jq -s -c 'def r(x): (((x) // 0)*1000|round)/10; def cell: (length) as $n | (map(.y - .a)|add/$n) as $g | (group_by(.ev) | map((map(.y - .a)|add) - ($g*length)) | map(.*.) | add) as $v | {n:$n, ev:(map(.ev)|unique|length), hit:r(map(.y)|add/$n), ask:r(map(.a)|add/$n), gap:r($g), se:r(($v|sqrt)/$n)}; map(select(.sp != "cbb" and .nt != null and .nt >= 4)) | group_by(.d + "|" + .lg) | map(.[0]) | map(. + {sh:(.ntk/.nt), sb:(if (.ntk/.nt) > 0.5 then "c_gt50" elif (.ntk/.nt) > 0.25 then "b_25_50" else "a_le25" end)}) | . as $U | {clean:($U|map(select(.bad|not))|group_by(.sb)|map({sb:.[0].sb} + cell)), bad:($U|map(select(.bad))|group_by(.sb)|map({sb:.[0].sb} + cell))}' CLA-842_scripts/e842_legs.jsonl
```

## S7. Settlement audit (A842-1), sealed-safe

```
jq -c 'select(.combo != null and (.combo | endswith("<COMBO9>")) and ((.ticker // "") | test("26DEC2[789]|26DEC3") | not) and .result != "hit") | {tk:.ticker, sd:.side, res:.result, ko:.kalshi_outcome, kv:.kalshi_value, tw:.ticket_won, pnl:.ticket_pnl, co:.cashed_out}' research/loss_autopsy/legs_all.jsonl
```
At-strike consistency check: select pre-holdout, non-sealed rows with `kalshi_value|tonumber == thr`, then group by side, result, `ticket_won` and `ticket_n_missed`. The only `ticket_won:true` rows with a miss are the three D. Jones Jr. STL rows.
