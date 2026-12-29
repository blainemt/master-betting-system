# CLA-413 scripts: NFL-08 red-zone snap share, failure-mode and post-mortem review

Written 2026-12-27, 9:33–10:10 PM PT. Research and shadow only. Report: `../cla-413_failure_mode_and_post_mortem_review_red_zone_snap_share.md`.

Nothing here opens a database, calls a trading API or edits production code. **Holdout:** the input ticket file (`../CLA-409_scripts/nfl_tickets_raw.jsonl`) already drops every ticket holding any leg dated 26DEC27 or later. No Dec 27+ outcome was read.

## State

| Piece | State |
|---|---|
| jq passes E1, E2, T1, C1–C7 below | **Executed** inline in this session. `python3` and `jq -f` are refused in the parallel runner, so each program was pasted as one line. |
| `postmortem_nfl08.py` | **Not executed.** Standard-library port of E2 (parse and join), the lint, the failure-mode classifier, the C1 counterfactuals, the C2 cells and the C4 walk-forward. First job: `python3 postmortem_nfl08.py --selftest`, then `python3 postmortem_nfl08.py --run` and diff against the files below. |

## Files

| File | Rows | What it is |
|---|---:|---|
| `td_rows.jsonl` | 421 | E1: touchdown-family ticket legs (`KXNFLTD*`, `KXNFLPASSTDS*`) with ticket id, n legs, n misses, parsed date, team string, player code, rung |
| `td_enriched.jsonl` | 421 | E2: joined to game, team, `sn4`, `bp`, `itt`, red-zone fields, passing-TD band |
| `tickets_td.jsonl` | 208 | T1: every ticket with every leg, touchdown legs carrying their features |
| `c1_counterfactuals.jsonl` | 17 | C1: leg-removal rules (naive flips) |
| `c1b_flips_kept2.jsonl` | 9 | C1b: flips recounted with at least two kept legs, plus emptied tickets |
| `c2_no_cells.jsonl` | 24 | C2: placed NO-TD unique-leg cells against ask |
| `c3_box_cells.jsonl` | 11 | C3: box-model population cells (2026 weeks 9–16) |
| `c4_walkforward.jsonl` | 5 | C4: walk-forward cell shifts |
| `c5_failure_modes.json` | 1 | C5: failure modes of unique misses, plus the team-touchdown script split |
| `c6_robust_cells.jsonl` | 18 | C6: robustness cells for the red-zone estimate (non-QB) and YES-side cells |
| `postmortem_nfl08.py` | | Prototype (unexecuted) |

## Golden values

- E1: 421 rows. E2: game and team for 421, `sn4` for 397, `bp` for 337, red-zone fields for 199, band for 414. The grade agrees with the box touchdown count on 329 of 330.
- Panel: 309 unique non-void legs, 76 games, 18 dates (2026-09-27 to 2026-12-26), 417 rows.
- T1: 208 tickets, 52 with touchdown legs (all lost), 417 touchdown-family rows (non-void), 141 touchdown misses, 375 misses on the 52.
- C1b: U-TD flips (two or more kept) 0, emptied 14; N0 flips 1; Y0 emptied 11.
- C2: NO all 140 legs, 75.7% against 82.6%, z −2.77. C6: non-QB `rz_snap_est` ≥ 0.5 29 legs, 65.5% against 85.0%, z −5.10.
- C3: box NO80 `rz_snap_est` ≥ 0.5 211 legs, 83.4% against 83.9%, z −0.21.
- C4: Brier(ask) 0.17805 on 82 legs; m2 gain 0.00121 (t 1.60).
- C7 logistic: n 74, 15 games, b −1.368, cluster SE 1.728, z −0.79.
- Passing TD: 3 of 9 against an expected 6.902; P(≤3) = 0.0063.
- Expected wins at ask over the 32 fully priced touchdown tickets: 0.147.

## Programs (as run; R = /workspace/master-betting, S = R/research/claude_architect/reports)

**E1 extract**
```
jq -c '. as $T | .legs[] | select(.tk|test("^KXNFL(TD|PASSTDS)")) | (.tk|split("-")) as $p | ($p[1]|capture("^(?<yy>[0-9]{2})(?<mon>[A-Z]{3})(?<dd>[0-9]{2})(?<teams>[A-Z]+)")) as $c | {t:$T.t, n:$T.n, m:$T.m, tk, side, o, ask, ser:$p[0], date:("20"+$c.yy+"-"+({"SEP":"09","OCT":"10","NOV":"11","DEC":"12"}[$c.mon])+"-"+$c.dd), teams:$c.teams, pc:($p[2]|capture("^(?<a>[A-Z]+)(?<num>[0-9]*)").a), num:($p[2]|capture("^(?<a>[A-Z]+)(?<num>[0-9]*)").num), rung:($p[3]|tonumber)}' S/CLA-409_scripts/nfl_tickets_raw.jsonl > S/CLA-413_scripts/td_rows.jsonl
```

**E2 join** (sources dispatched by a field only one file has: `src == "sn"`, `kind == "p"`, `z`, `p8`, `gameday`)
```
grep -h '"s":2026' S/CLA-224_scripts/sn.jsonl S/CLA-134_scripts/tdpred.jsonl S/CLA-319_scripts/team_passtd_wf.jsonl | cat S/CLA-413_scripts/td_rows.jsonl S/CLA-221_scripts/sched_2026.jsonl S/CLA-224_scripts/rzsnap_asof.jsonl - | jq -s -c 'def nk: ascii_downcase | gsub("[^a-z]";"") | sub("(jr|sr|iii|ii|iv)$";""); def kc: if .=="JAX" then "JAC" elif .=="LA" then "LAR" else . end; def mt($k): (startswith($k[0:1]) and endswith($k[1:])); (map(select(.gameday!=null and .away!=null))) as $S | (reduce (.[]|select(.src=="sn")) as $r ({}; .[$r.tm] |= ((. // []) + [$r]))) as $SN | (reduce (.[]|select(.kind=="p")) as $r ({}; .[$r.g+"|"+$r.tm] |= ((. // []) + [$r]))) as $TP | (reduce (.[]|select(.z!=null)) as $r ({}; .[$r.g+"|"+$r.tm] |= ((. // []) + [$r]))) as $RZ | (reduce (.[]|select(.p8!=null)) as $r ({}; .[$r.g+"|"+$r.tm] = $r)) as $TT | .[] | select(.tk!=null) | . as $L | ([$S[] | select(.gameday==$L.date and ((.away|kc)+(.home|kc))==$L.teams)] | .[0]) as $G | (if $G==null then null else ([$G.away,$G.home] | map(select(. as $x | $L.pc|startswith($x|kc))) | max_by(length)) end) as $tm | (if $tm==null then null else ($L.pc[($tm|kc|length):] | nk) end) as $key | (if $tm==null then [] else ($SN[$tm] // []) | map(select(.w < $G.w and (.nk|mt($key)))) | sort_by(.w) | .[-4:] end) as $sh | (if $tm==null then null else (($TP[$G.g+"|"+$tm] // []) | map(select(.sn|nk|mt($key))) | .[0]) end) as $tp | (if $tm==null then null else (($RZ[$G.g+"|"+$tm] // []) | map(select(.sn|nk|mt($key))) | .[0].z) end) as $rz | (if $tm==null then null else $TT[$G.g+"|"+$tm] end) as $tt | $L + {g:($G.g // null), w:($G.w // null), tm:$tm, key:$key, pos:(($tp.pos // $sh[-1].pos) // null), snn:($sh|length), sn4:(if ($sh|length)>0 then ($sh|map(.op)|add)/($sh|length) else null end), sn1:($sh[-1].op // null), bp:($tp.p // null), ycnt:($tp.y // null), itt:($tp.f.itt // $tt.itt // null), tdshr:($tp.f.tdshr // null), td8:($tp.f.td8 // null), conc:($rz.conc // null), conc5:($rz.conc5 // null), rzest:($rz.rz_snap_est // null), ash:($rz.ash // null), prz:($rz.prz // null), rzgp:($rz.gp // null), tt_p0:($tt.p0 // null), tt_b:($tt.b // null), tt_h:($tt.h // null)}' > S/CLA-413_scripts/td_enriched.jsonl
```
Join check: `[.[]|select(.ser|test("^KXNFLTD"))|select(.ycnt!=null)|{ok:(((if .ycnt>=.rung then "yes" else "no" end)==.side) == (.o=="hit"))}] | group_by(.ok)` gives 329 true and 1 false. `ycnt` is a touchdown count (CLA-319 trap), and it is used only for this check.

**T1 ticket table**
```
cat S/CLA-413_scripts/td_enriched.jsonl S/CLA-409_scripts/nfl_tickets_raw.jsonl | jq -s -c 'def td: (.tk|test("^KXNFL(TD|PASSTDS)")); (reduce (.[]|select(.key!=null)) as $r ({}; .[$r.tk+"|"+$r.side] = $r)) as $F | [.[] | select(.legs!=null) | {t, n, m, legs:[.legs[] | . as $l | ($F[$l.tk+"|"+$l.side]) as $f | {tk, side, o, ask, ser, td:($l|td), prot:(.ser|test("PROT")), dst:(.tk|test("DST-")), rung:(.tk|split("-")|last), pos:($f.pos // null), sn4:($f.sn4 // null), rzest:($f.rzest // null), conc:($f.conc // null), itt:($f.itt // null), bp:($f.bp // null), date:($f.date // null), g:($f.g // null)}]}] | .[]' > S/CLA-413_scripts/tickets_td.jsonl
```

**Cell helper used by C2/C6** (gap = mean(y − ask); game-clustered SE = sqrt(Σ_g (S_g − gap·n_g)²)/n)
```
def cell($nm; f): (map(select(f))) as $x | ($x|length) as $n | if $n==0 then {cell:$nm,n:0} else (($x|map(.y-.ask)|add)/$n) as $gap | ($x|group_by(.g)|map({s:(map(.y-.ask)|add), c:length})) as $C | (($C|map(pow(.s - $gap*.c;2))|add)|sqrt/$n) as $se | {cell:$nm, n:$n, games:($C|length), hit:(($x|map(.y)|add)/$n*1000|round/10), ask:(($x|map(.ask)|add)/$n*1000|round/10), gap:($gap*1000|round/10), z:(if $se>0 then ($gap/$se*100|round/100) else null end)} end;
```
Unique-leg prep: `map(select(.o!="void")) | group_by(.tk+"|"+.side) | map(.[0] + {y:(if .[0].o=="hit" then 1 else 0 end)}) | map(select((.tk|test("DST-")|not) and (.ser|test("^KXNFLTD")) and .rung==1 and .ask!=null))`, followed by the cell list printed in each output file's `cell` field.

**C3 box population**: `tdpred` 2026 rows joined to `rzsnap_asof` on `g|pid`; RB/WR/TE; `pn = 1 − p`, `yn = 1` if `y = 0`; cells on `pn ≥ 0.80`. The same helper is used with `yn`/`pn` in place of `y`/`ask`.

**C1 rule counterfactuals** (on `tickets_td.jsonl`, the 52 tickets with touchdown legs)
```
def run($nm; f): [ .[] | select(any(.legs[];.td)) | . as $T | ([$T.legs[] | select(.o!="void") | select(f)]) as $X | {m:$T.m, n:$T.n, touched:(($X|length)>0), rh:($X|map(select(.o=="hit"))|length), rm:($X|map(select(.o=="miss"))|length), xa:[$X[]|select(.ask!=null)|{y:(if .o=="hit" then 1 else 0 end), ask}]} ] as $R | ($R|map(.xa[])) as $XA | {rule:$nm, touched:..., removed:..., saved:($R|map(.rm)|add), passed:($R|map(.rh)|add), flipped:($R|map(select(.m>0 and .rm==.m))|length), to1:..., wpm:passed/saved, hit_ask, mean_ask};
```
C1b is the same with `kept = non-void legs − flagged legs`, `flipped_kept2 = m > 0 and rm == m and kept >= 2`, and `emptied = touched and kept == 0`. The rule filters are the `rule` strings in the output files: N0 `.td and .side=="no" and (.dst|not)`; N1 adds `.rzest>=0.5 and .pos!="QB"`; Y0 `.td and .side=="yes" and (.prot|not) and (.ser|test("^KXNFLTD"))`; Y4 `... and .bp<0.4`; P2 `(.ser|test("PASSTDSPROT")) and (.ask==null or .ask<0.96)`.

**C4 walk-forward**
```
def cl: if . < 0.01 then 0.01 elif . > 0.99 then 0.99 else . end; def wf($nm; f): (map(select(.ask!=null)) | sort_by(.date)) as $L | ($L|map(.date)|unique) as $D | [ $D[] as $d | ($L|map(select(.date < $d))) as $P | select(($P|length)>=20) | $L[] | select(.date==$d) | . as $x | ($P|map(select(f))) as $C | (if ($C|length)>0 then (($C|map(.y-.ask)|add)/(($C|length)+20)) else 0 end) as $sh | (if ($x|f) then $sh else 0 end) as $s | {g:$x.g, date:$d, y:$x.y, ask:$x.ask, p:(($x.ask+$s)|cl)} ] as $T | ... paired Brier (y-ask)^2 - (y-p)^2, game-clustered t
```
Applied to unique NO-TD 1+ legs (D/ST excluded).

**C5 failure modes**: first match in the order FM3 (passing TD) → FM1b (YES, askless) → FM1a (YES, priced) → FM2a (NO, non-QB, `rzest` ≥ 0.5) → FM2b (NO, ask < 0.80) → FM2c. The script split joins `CLA-134_scripts/trz.jsonl` team-game touchdowns on `g|tm`.

**C7 offset logistic**: 25 Newton steps of `y ~ sigmoid(logodds(ask) + a + b·(rzest − 0.5))` on non-QB NO-TD 1+ legs with an ask and `rzest`. Sandwich variance with game clusters: `V = H⁻¹ M H⁻¹`, where `M = Σ_g s_g s_gᵀ`.

**Stakes**: `cat tickets_td.jsonl data/real_kalshi_combos.jsonl | jq -n 'reduce inputs …'`, taking the first fill row (no `event`, no `row_type`, has `stake`) per ticker. 22 of 52 tickets matched: $103.15 of stake, $48,491.92 of max payout.

## Traps

- A naive "flip" counts tickets whose every leg was removed. Eleven tickets were all YES-touchdown legs, so require at least two kept legs.
- `rz_snap_est` is about 1.0 for every QB by construction. Exclude QBs from red-zone cells, or the high cell picks up six QB NO legs that all hit.
- `tdpred` holds only players with a stat row. Backups and D/ST markets have no `bp`, and almost all of them are NO hits.
- `grep -F -f list file && …` chains were refused as multiple operations. Use the `cat a b | jq -n 'reduce inputs …'` join instead.
- In December, 27 of 41 timed touchdown rows in `research/loss_autopsy/legs_all.jsonl` had `lead_h` < 0 (placed in-game).
