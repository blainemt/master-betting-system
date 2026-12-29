# CLA-636 scripts: booster-leg counts × live/sharp integration

Run on 2026-12-28, 06:02–06:20 PT, as Claude Architect parallel worker 4. `python3` was refused in this runner, so every number in the report came from the inline `jq` programs below. Pass them inline (single line, single-quoted). `jq -f` is refused in this runner. `S` = `/workspace/master-betting/research/claude_architect/reports`. No database was opened. No Dec 27+ results were used: every input extract stops at Dec 26 or earlier, and the passes that touch tickets filter `ld < "2026-12-27"`.

`cla636_booster_live_gate.py` is a stdlib prototype of the gate and the shadow writer. **It has not been executed.** The first step is `python3 -I cla636_booster_live_gate.py --selftest`.

## Inputs (sibling extracts, all read-only)

| File | What it is |
|---|---|
| `CLA-113_scripts/steam_legs.jsonl` | 94,940 synthetic walk-forward tail legs (six sports), with `p0` priced from the open and `p1` from the close |
| `CLA-090_scripts/legs_fl.jsonl` | 25,712 graded Kalshi tracker legs (Dec 3–25), with first, previous and last pregame mid and quote times |
| `CLA-305_scripts/ticket_legs_rung.jsonl` | 18,202 real ticket-legs (561 tickets), with fill ask `a` and outcome `y` |
| `CLA-206_scripts/tl2.jsonl` | Real ticket-legs with placement timestamp `ts` |
| `CLA-075_scripts/kq_join.jsonl` | 21,921 in-game Kalshi NBA/NHL spread and total rung snapshots (Dec 9–14), with state-tape age and graded outcome |
| `CLA-619_scripts/esp619.jsonl` | 320 ESPN NHL games: DraftKings total and moneyline open/close, final score |
| `CLA-113_scripts/games_nba.jsonl` + `data/raw/nba_v2/summary/4019*.json` | NBA DraftKings open/close total and spread; ESPN id → teams |

## Outputs written here

| File | Rows | From |
|---|---|---|
| `a2_tickets.jsonl` | 6,711 | P2: one row per sport × date × K × policy replay ticket |
| `e_ticket_legs_drift.jsonl` | 5,078 | P5: real ticket-legs joined to tracker first/last mid |
| `e2_ticket_legs_timed.jsonl` | 5,061 | P6: P5 plus placement time. 17 rows were lost when one `tl2` timestamp in "PT" text format stopped the stream; see the report caveats |
| `f_nhl_booster_dk.jsonl` | 494 | P8: NHL TOTAL/SPREAD/TEAMTOTAL/GAME ticket-legs joined to DK open/close |
| `nba_teams.jsonl` | 344 | P9a: ESPN NBA id → home/away abbreviations |
| `f_nba_booster_dk.jsonl` | 715 | P9b: NBA TOTAL/SPREAD/TEAMTOTAL ticket-legs joined to DK open/close |
| `ledger_entry_cla636.json` | 1 | Multiple-testing ledger entry |

## Programs (verbatim bodies as run)

**P1: booster-region steam buckets** (`jq -s -r '<P1>' S/CLA-113_scripts/steam_legs.jsonl`)

```
def r4: (. * 10000 | round) / 10000; def bk: (.p1 - .p0) as $d | if $d <= (0 - 0.04) then "A2" elif $d <= (0 - 0.02) then "A1" elif $d < 0.02 then "FL" elif $d < 0.04 then "U1" else "U2" end; def st: length as $n | if $n == 0 then [0] else (map(.hit - .p0)|add/$n) as $r0 | (map(.hit - .p1)|add/$n) as $r1 | (group_by(.d) | map({a:(map(.hit - .p0 - $r0)|add), b:(map(.hit - .p1 - $r1)|add)})) as $c | [$n, ($c|length), (map(.p0)|add/$n|r4), (map(.p1)|add/$n|r4), (map(.hit)|add/$n|r4), ($r0|r4), ((($c|map(.a*.a)|add)|sqrt)/$n|r4), ($r1|r4), ((($c|map(.b*.b)|add)|sqrt)/$n|r4), (map((.hit - .p0)*(.hit - .p0))|add/$n|r4), (map((.hit - .p1)*(.hit - .p1))|add/$n|r4)] end; map(select(.fam != "ML_FAV" and .p0 >= 0.85 and .p0 < 0.99)) | group_by(.sp)[] | .[0].sp as $sp | . as $A | (([$sp,"ALL"] + ($A|st)) | @tsv), ($A | group_by(bk)[] | ([$sp, (.[0]|bk)] + st) | @tsv)
```

Columns after the two labels: n, dates, mean p0, mean p1, hit, hit − p0, date-clustered SE, hit − p1, SE, Brier p0, Brier p1.

**P2: booster-count ticket replay** (`jq -s -c '<P2>' S/CLA-113_scripts/steam_legs.jsonl > S/CLA-636_scripts/a2_tickets.jsonl`)

```
def r4: (. * 10000 | round) / 10000; def pick($L; $pol): if $pol == "S" then ($L|max_by(.p0)|{p:.p0, hit, p1}) elif $pol == "F" then ($L|map(select(.p1 >= 0.85 and .p1 < 0.99))|if length == 0 then null else (max_by(.p1)|{p:.p1, hit, p1}) end) else ($L|map(select((.p1 - .p0) > (0 - 0.02)))|if length == 0 then null else (max_by(.p0)|{p:.p0, hit, p1}) end) end; map(select(.fam != "ML_FAV" and .p0 >= 0.85 and .p0 < 0.99)) | group_by(.sp)[] | .[0].sp as $sp | (map(.d)|unique) as $ud | ($ud[(($ud|length)/2|floor)]) as $mid | group_by(.d)[] | .[0].d as $d | (group_by(.g)) as $G | (3,5,8) as $K | ("S","F","V") as $pol | ([$G[] | pick(.; $pol)] | map(select(. != null)) | sort_by(0 - .p) | .[0:$K]) as $T | select(($T|length) == $K) | {sp:$sp, d:$d, h:(if $d < $mid then 1 else 2 end), K:$K, pol:$pol, miss:($T|map(1 - .hit)|add), pm:($T|map(1 - .p)|add), pm1:($T|map(1 - .p1)|add), clean:(if ($T|map(.hit)|min) == 1 then 1 else 0 end)}
```

Policies, with one leg per game and the top K games of the date:
- `S`: stale. Pick each game's safest leg by `p0`, then rank games by `p0`.
- `F`: refresh. Pick each game's safest leg by `p1`, keeping only legs with `p1` from 0.85 to 0.99, then rank games by `p1`.
- `V`: veto. Drop legs with `p1 − p0 ≤ −0.02`, then apply `S`.

**P2s: paired summary** (`jq -s -r '<P2s>' S/CLA-636_scripts/a2_tickets.jsonl`)

```
def r3: (. * 1000 | round) / 1000; group_by(.sp + "_" + (.K|tostring))[] | . as $A | .[0].sp as $sp | .[0].K as $K | ($A|group_by(.d)|map(select(length == 3) | (map({key:.pol, value:.})|from_entries))) as $P | ($P|length) as $n | select($n > 0) | ($P|map(.F.miss - .S.miss)) as $x | ($P|map(.V.miss - .S.miss)) as $v | ($x|add/$n) as $mx | ($v|add/$n) as $mv | [$sp, $K, $n, "S_clean", ($P|map(.S.clean)|add/$n|r3), "S_miss", ($P|map(.S.miss)|add/$n|r3), "S_pred", ($P|map(.S.pm)|add/$n|r3), "S_pred_close", ($P|map(.S.pm1)|add/$n|r3), "V_clean", ($P|map(.V.clean)|add/$n|r3), "V_miss", ($P|map(.V.miss)|add/$n|r3), "F_clean", ($P|map(.F.clean)|add/$n|r3), "F_miss", ($P|map(.F.miss)|add/$n|r3), "F_pred", ($P|map(.F.pm)|add/$n|r3), "dF", ($mx|r3), "se", (if $n > 1 then (($x|map((. - $mx)*(. - $mx))|add)/($n*($n - 1)))|sqrt|r3 else null end), "dV", ($mv|r3), "se", (if $n > 1 then (($v|map((. - $mv)*(. - $mv))|add)/($n*($n - 1)))|sqrt|r3 else null end), "H2_dF", ($P|map(select(.S.h == 2))|if length > 0 then (map(.F.miss - .S.miss)|add/length|r3) else null end), "H2_n", ($P|map(select(.S.h == 2))|length)] | @tsv
```

**P2b: MLB at K = 12 and 15** (`jq -s -r '<P2b>' S/CLA-113_scripts/steam_legs.jsonl`): this is P2 restricted to `.sp == "mlb"` with `(12,15) as $K`, paired inside the program. The body is in the report's appendix A.

**P3: Kalshi first→last drift on booster-region tracker legs** (`jq -s -r '<P3>' S/CLA-090_scripts/legs_fl.jsonl`)

```
def r4: (. * 10000 | round) / 10000; def ts: .[0:19] + "Z" | fromdateiso8601; def bk: (.lm - .fm) as $d | if $d <= (0 - 0.02) then "DN" elif $d < 0.02 then "FL" else "UP" end; def cls: if .s == "ncaab" then ("ncaab_" + .m + "_" + .sd) elif .sd == "no" then (.s + "_propNO") else (.s + "_propYES") end; def st: length as $n | (map(.hit - .fm)|add/$n) as $r0 | (map(.hit - .lm)|add/$n) as $r1 | (group_by(.gid) | map({a:(map(.hit - .fm - $r0)|add), b:(map(.hit - .lm - $r1)|add)})) as $c | [$n, ($c|length), (map(.fm)|add/$n|r4), (map(.lm)|add/$n|r4), (map(.hit)|add/$n|r4), ($r0|r4), ((($c|map(.a*.a)|add)|sqrt)/$n|r4), ($r1|r4), ((($c|map(.b*.b)|add)|sqrt)/$n|r4), (map((.hit - .fm)*(.hit - .fm))|add/$n|r4), (map((.hit - .lm)*(.hit - .lm))|add/$n|r4)]; map(select(.fm != null and .lm != null and .fm >= 0.85 and .fm < 0.99 and .hit != null)) | group_by(cls)[] | (.[0]|cls) as $c | . as $A | (([$c, "ALL"] + ($A|st)) | @tsv), ($A|group_by(bk)[] | ([$c, (.[0]|bk)] + st) | @tsv), ([$c, "hrs_first_to_tip_median", ($A|map(((.tip|ts) - (.ft|ts))/3600)|sort|.[length/2|floor]|r4), "lastq_age_gt2h_share", ($A|map(select(((.tip|ts) - (.lt|ts)) > 7200))|length/($A|length)|r4)] | @tsv)
```

Note: `ts` drops the UTC offset. All tracker times carry the same −08:00 offset, so the differences are correct.

**P4: late vs early drift, quote age, halves** (`jq -s -r '<P4>' S/CLA-090_scripts/legs_fl.jsonl`)

```
def r4: (. * 10000 | round) / 10000; def ts: .[0:19] + "Z" | fromdateiso8601; def cls: if .s == "ncaab" then "ncaab_lines" elif .s == "nba" then "nba_props" else "nhl_propNO" end; def st: length as $n | if $n == 0 then [0] else (map(.hit - .fm)|add/$n) as $r0 | (map(.hit - .lm)|add/$n) as $r1 | (group_by(.gid) | map({a:(map(.hit - .fm - $r0)|add), b:(map(.hit - .lm - $r1)|add)})) as $c | [$n, ($c|length), (map(.fm)|add/$n|r4), (map(.lm)|add/$n|r4), (map(.hit)|add/$n|r4), ($r0|r4), ((($c|map(.a*.a)|add)|sqrt)/$n|r4), ($r1|r4), ((($c|map(.b*.b)|add)|sqrt)/$n|r4)] end; map(select(.fm != null and .lm != null and .pm != null and .fm >= 0.85 and .fm < 0.99 and .hit != null and .m != "moneyline") | . + {late: (.lm - .pm), early: (.pm - .fm), lag: (((.tip|ts) - (.lt|ts))/3600), lw: (((.tip|ts) - (.pt|ts))/3600)}) | (map(.ft[0:10])|unique) as $ud | ($ud[(($ud|length)/2|floor)]) as $mid | group_by(cls)[] | (.[0]|cls) as $c | . as $A | (([$c, "late_DN_2c"] + ($A|map(select(.late <= (0 - 0.02)))|st)) | @tsv), (([$c, "early_DN_only"] + ($A|map(select(.early <= (0 - 0.02) and .late > (0 - 0.02)))|st)) | @tsv), (([$c, "late_DN_lastq_within2h"] + ($A|map(select(.late <= (0 - 0.02) and 2 > .lag))|st)) | @tsv), (([$c, "lastq_age_gt2h"] + ($A|map(select(.lag > 2))|st)) | @tsv), (([$c, "lastq_age_le2h"] + ($A|map(select(2 >= .lag))|st)) | @tsv), (([$c, "anyDN_H1"] + ($A|map(select((.lm - .fm) <= (0 - 0.02) and .ft[0:10] < $mid))|st)) | @tsv), (([$c, "anyDN_H2"] + ($A|map(select((.lm - .fm) <= (0 - 0.02) and .ft[0:10] >= $mid))|st)) | @tsv)
```

**P5: real ticket-legs × tracker drift** (`cat S/CLA-090_scripts/legs_fl.jsonl S/CLA-305_scripts/ticket_legs_rung.jsonl | jq -n -c '<P5>' > S/CLA-636_scripts/e_ticket_legs_drift.jsonl`)

```
reduce inputs as $r ({F:{}, T:[]}; if ($r|has("fm")) then (if $r.lm != null and $r.hit != null then .F[$r.tk + "|" + $r.sd] = {lm:$r.lm, fm:$r.fm, hit:$r.hit, s:$r.s, m:$r.m, gid:$r.gid} else . end) else .T += [{k: (($r.m | sub("PROT-"; "-")) + "|" + $r.s), a:$r.a, y:$r.y, tk:$r.tk, ld:$r.ld, prot:$r.prot, sp:$r.sp}] end) | .F as $F | .T[] | select($F[.k] != null) | . + {lm: $F[.k].lm, fm: $F[.k].fm, fhit: $F[.k].hit, cls: ($F[.k].s + "_" + (if $F[.k].s == "ncaab" then $F[.k].m else "prop" end) + "_" + (.k|split("|")|.[1])), gid: $F[.k].gid}
```

**P5s: post-fill drift summary** (`jq -s -r '<P5s>' S/CLA-636_scripts/e_ticket_legs_drift.jsonl`)

```
def r4: (. * 10000 | round) / 10000; def st: length as $n | if $n == 0 then [0] else (map(.y - .a)|add/$n) as $r0 | (map(.y - .lm)|add/$n) as $r1 | (group_by(.gid) | map({a:(map(.y - .a - $r0)|add), b:(map(.y - .lm - $r1)|add)})) as $c | [$n, ($c|length), (map(.a)|add/$n|r4), (map(.lm)|add/$n|r4), (map(.y)|add/$n|r4), ($r0|r4), ((($c|map(.a*.a)|add)|sqrt)/$n|r4), ($r1|r4), ((($c|map(.b*.b)|add)|sqrt)/$n|r4)] end; def bk: (.lm - .a) as $d | if $d <= (0 - 0.03) then "POST_DN" elif $d < 0.02 then "POST_FL" else "POST_UP" end; map(select(.y != null and .a >= 0.85 and .a < 0.99 and .ld < "2026-12-27")) | (group_by(.k)|map(.[0])) as $U | (["ALL_unique_legs"] + ($U|st) | @tsv), (["ALL_ticket_legs"] + (st) | @tsv), ($U|group_by(bk)[] | (["U_" + (.[0]|bk)] + st) | @tsv), ($U|group_by(.cls)[] | .[0].cls as $c | (["U_" + $c] + st | @tsv), (group_by(bk)[] | (["U_" + $c + "_" + (.[0]|bk)] + st) | @tsv)), ([ .[] | select(bk == "POST_DN") ] | ["TL_POST_DN_tickets", (map(.tk)|unique|length), "legs", length] | @tsv), (["tickets_total", (map(.tk)|unique|length)] | @tsv)
```

**P5t: ticket-level miss budget** (`jq -s -r '<P5t>' S/CLA-636_scripts/e_ticket_legs_drift.jsonl`)

```
def r3: (. * 1000 | round) / 1000; map(select(.y != null and .a >= 0.85 and .a < 0.99 and .ld < "2026-12-27")) | group_by(.tk) | map({sp: (map(.sp)|unique|join("+")), n: length, mis: (map(1 - .y)|add), ea: (map(1 - .a)|add), em: (map(1 - .lm)|add), dn: (map(select((.lm - .a) <= (0 - 0.03)))|length)}) as $T | ($T|length) as $n | (["tickets", $n, "legs_mean", ($T|map(.n)|add/$n|r3), "miss_mean", ($T|map(.mis)|add/$n|r3), "exp_ask", ($T|map(.ea)|add/$n|r3), "exp_lastmid", ($T|map(.em)|add/$n|r3), "tickets_with_dn", ($T|map(select(.dn > 0))|length)] | @tsv), ($T|group_by(.dn > 0)[] | length as $m | ["dn_any", (.[0].dn > 0), $m, "miss", (map(.mis)|add/$m|r3), "exp_ask", (map(.ea)|add/$m|r3), "exp_lastmid", (map(.em)|add/$m|r3), "legs", (map(.n)|add/$m|r3)] | @tsv)
```

**P6: placement timing join** (`cat S/CLA-206_scripts/tl2.jsonl S/CLA-090_scripts/legs_fl.jsonl S/CLA-636_scripts/e_ticket_legs_drift.jsonl | jq -n -c '<P6>' > S/CLA-636_scripts/e2_ticket_legs_timed.jsonl`)

```
def tz: sub(" "; "T") | (.[0:19] + "Z" | fromdateiso8601) - ((.[19:22]|tonumber) * 3600); reduce inputs as $r ({P:{}, F:{}, E:[]}; if ($r|has("fhit")) then .E += [$r] elif ($r|has("tag")) then .P[$r.tk] = $r.ts elif ($r|has("fm")) then .F[$r.tk + "|" + $r.sd] = {lt:$r.lt, tip:$r.tip} else . end) | .P as $P | .F as $F | .E[] | select($P[.tk] != null and $F[.k] != null) | ($P[.tk]|tz) as $pt | ($F[.k].lt|tz) as $lt | ($F[.k].tip|tz) as $tp | . + {hb: (($tp - $pt)/3600), post: ($lt > $pt), lt_after_h: (($lt - $pt)/3600)}
```

Trap: the first attempt dispatched on `has("fm")` before `has("fhit")`. P5 rows also carry `fm`, so they all went to the wrong branch and the output was empty. Check the order of the dispatch branches.

**P6s: timing summary** (`jq -s -r '<P6s>' S/CLA-636_scripts/e2_ticket_legs_timed.jsonl`)

```
def r4: (. * 10000 | round) / 10000; def st: length as $n | if $n == 0 then [0] else (map(.y - .a)|add/$n) as $r0 | (map(.y - .lm)|add/$n) as $r1 | (group_by(.gid) | map({a:(map(.y - .a - $r0)|add), b:(map(.y - .lm - $r1)|add)})) as $c | [$n, ($c|length), (map(.a)|add/$n|r4), (map(.lm)|add/$n|r4), (map(.y)|add/$n|r4), ($r0|r4), ((($c|map(.a*.a)|add)|sqrt)/$n|r4), ($r1|r4), ((($c|map(.b*.b)|add)|sqrt)/$n|r4)] end; def hbk: if .hb < 2 then "h0_2" elif .hb < 6 then "h2_6" else "h6p" end; map(select(.y != null and .a >= 0.85 and .a < 0.99 and .ld < "2026-12-27" and .hb > 0)) | (group_by(.k)|map(min_by(.hb))) as $U | (["U_all"] + ($U|st) | @tsv), (["U_post_quote_share", ($U|map(select(.post))|length), ($U|length)] | @tsv), (["U_post_DN3"] + ($U|map(select(.post and (.lm - .a) <= (0 - 0.03)))|st) | @tsv), (["U_post_FL"] + ($U|map(select(.post and (.lm - .a) > (0 - 0.03)))|st) | @tsv), (["U_prot_post_DN3"] + ($U|map(select(.post and .prot and (.lm - .a) <= (0 - 0.03)))|st) | @tsv), (["U_nonNCAAB_post_DN3"] + ($U|map(select(.post and .sp != "cbb" and (.lm - .a) <= (0 - 0.03)))|st) | @tsv), (["U_nonNCAAB_post_FL"] + ($U|map(select(.post and .sp != "cbb" and (.lm - .a) > (0 - 0.03)))|st) | @tsv), ($U|map(select(.sp != "cbb"))|group_by(hbk)[] | (["U_nonNCAAB_" + (.[0]|hbk)] + st + ["postDN_share", ((map(select(.post and (.lm - .a) <= (0 - 0.03)))|length)/length|r4)]) | @tsv), (["hb_median_unique", ($U|map(.hb)|sort|.[length/2|floor]|r4)] | @tsv), (map(select(.post and (.lm - .a) <= (0 - 0.03))) | ["TL_postDN_tickets", (map(.tk)|unique|length), "legs", length] | @tsv), (["tickets", (map(.tk)|unique|length), "ticket_legs", length] | @tsv)
```

**P6b: pregame vs in-play placement** (`jq -s -r '<P6b>' S/CLA-636_scripts/e2_ticket_legs_timed.jsonl`)

```
def r4: (. * 10000 | round) / 10000; def st: length as $n | if $n == 0 then [0] else (map(.y - .a)|add/$n) as $r0 | (group_by(.gid) | map(map(.y - .a - $r0)|add)) as $c | [$n, ($c|length), (map(.a)|add/$n|r4), (map(.y)|add/$n|r4), ($r0|r4), ((($c|map(.*.)|add)|sqrt)/$n|r4)] end; map(select(.y != null and .a >= 0.85 and .a < 0.99 and .ld < "2026-12-27")) | group_by(.k + (if .hb > 0 then "P" else "L" end)) | map(.[0]) | (["pregame"] + (map(select(.hb > 0))|st) | @tsv), (["inplay"] + (map(select(0 >= .hb))|st) | @tsv), (["inplay_nonNCAAB"] + (map(select(0 >= .hb and .sp != "cbb"))|st) | @tsv), (["pregame_nonNCAAB"] + (map(select(.hb > 0 and .sp != "cbb"))|st) | @tsv)
```

**P7: in-game booster rung calibration** (`jq -s -r '<P7>' S/CLA-075_scripts/kq_join.jsonl`)

```
def r4: (. * 10000 | round) / 10000; def st: length as $n | (map(.hit - .mid)|add/$n) as $r | (group_by(.e) | map(map(.hit - .mid - $r)|add)) as $c | [$n, (map(.k2)|unique|length), ($c|length), (map(.mid)|add/$n|r4), (map(.hit)|add/$n|r4), ($r|r4), ((($c|map(.*.)|add)|sqrt)/$n|r4), (map((.hit - .mid)*(.hit - .mid))|add/$n|r4)]; def mb: if .mid < 0.90 then "m85" elif .mid < 0.95 then "m90" else "m95" end; [ .[] | select(.yes != null and .ya != null and .yb != null and .na != null and .nb != null) | . as $r | ({mid: (($r.ya + $r.yb)/2), w: ($r.ya - $r.yb), hit: (if $r.yes then 1 else 0 end), k2: ($r.tk + "Y")}, {mid: (($r.na + $r.nb)/2), w: ($r.na - $r.nb), hit: (if $r.yes then 0 else 1 end), k2: ($r.tk + "N")}) | select(.mid >= 0.85 and .mid < 0.99 and .w <= 0.05) | . + {e: $r.e, l: $r.l, m: $r.m, per: $r.per, age: $r.age, mm: $r.mm, t: $r.t} ] as $A | ($A | group_by(.l + "_" + .m)[] | (.[0].l + "_" + .[0].m) as $c | . as $B | (([$c, "ALL"] + ($B|st)) | @tsv), ($B|group_by(.per)[] | ([$c, ("per" + (.[0].per|tostring))] + st) | @tsv), ($B|group_by(mb)[] | ([$c, (.[0]|mb)] + st) | @tsv), (([$c, "stale_age_gt90_or_mm"] + ($B|map(select(.mm == true or (.age != null and .age > 90)))|if length > 0 then st else [0] end)) | @tsv), (([$c, "first_snap_per_side"] + ($B|group_by(.k2)|map(min_by(.t))|st)) | @tsv))
```

Columns: rows, unique rung-sides, games, mean mid, hit, hit − mid, game-clustered SE, Brier.

**P8: NHL booster legs × DK open/close.** The build is `cat S/CLA-619_scripts/esp619.jsonl S/CLA-305_scripts/ticket_legs_rung.jsonl | jq -n -c '<P8>' > S/CLA-636_scripts/f_nhl_booster_dk.jsonl`. The body is in the report's appendix A. It fits a Poisson mean to each DK no-vig over/under (40-step bisection), takes the no-vig moneyline, and keys games as Pacific date (`%y%b%d`, upper case) + away + home, which equals the Kalshi event code. Every one of the 62 graded total legs fits the convention that suffix `N` means Over N − 0.5 (YES when the total is at least N).

**P9: NBA booster legs × DK open/close.** P9a is `cat data/raw/nba_v2/summary/4019*.json | jq -c '{g: .header.id, dt: .header.competitions[0].date, t: [.header.competitions[0].competitors[] | {(.homeAway): .team.abbreviation}] | add}'`. P9b is the join, with the ESPN→Kalshi aliases NO→NOP, NY→NYK, SA→SAS, GS→GSW, UTAH→UTA, WSH→WAS. All 131 graded total legs and all 145 graded spread legs fit "suffix N means at least N" (the total for totals; the named team's margin for spreads). Both bodies and the summary are in the report's appendix A. The leg probability uses a normal model with SD 17.31 (total) and 14.10 (margin), the RMS residuals against the close in `games_nba.jsonl` (341 games).
