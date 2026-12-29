# CLA-425 scripts: foul-trouble rate (NBA-09) failure-mode and post-mortem review

Run from the repo root. Everything is read-only. The inputs are JSONL extracts written by earlier briefs: CLA-236 (foul states and as-of features), CLA-417 (placed ticket-legs from `research/loss_autopsy/legs_all.jsonl` and Dec 26 `leg_grades`), CLA-055 (Dabble) and `research/loss_autopsy/counterfactuals_all.jsonl`. No SQLite, parquet, network source or Dec 27+ result was opened.

`python3` was refused in this runner. Every executed step below is an inline single-line `jq` program, reproduced here as run. Two caveats:
- The commands used absolute paths. `R` stands for `/workspace/master-betting/research/claude_architect/reports`.
- `cla425_foul_pm.py` is a port that was **never executed**.

## Files

| File | Rows | Content |
|---|---:|---|
| `p425.jsonl` | 2,764 | One row per unique placed NBA player leg, Dec 1–25 (`dt + tkr + side`). Fields: `ntk` (tickets carrying the leg), `sole` (tickets where it was the only miss), and the join to CLA-236's `stage_b_asof.jsonl` (2,062 matched: 1,754 by player id, 308 by the ticker name key). Realised fields: `ev` foul states, `min`, `pf`, `q`, box `pts/reb/ast`. As-of fields: `n`, `b10`, `ftr`, `pft`, `pf36`, `p5r`, `pullr`, `ntr`, `bc`, `nbc`, `L`, plus team and opponent whistle fields `Tn/Tpf/Tfd`, `On/Opf/Ofd` |
| `a3_flags_placed.jsonl` | 30 | The 10 frozen CLA-236 flags × 3 leg classes on placed legs: flagged vs rest, hit − ask, game-clustered SE |
| `a4_ticket_replay.jsonl` | 9 | Drop replay on the 222 Dec 1–25 tickets (rules plus three oracles) |
| `a5_dec26_flags.json` | 3 | Dec 26 forward day by class: foul classes lo/mid/hi, `pft ≥ 0.17`, 90–96c band |
| `a6_tracker_passed.json` | 2 | Tracker legs (CLA-236 `legs236.jsonl`; narrow, 85c+, pre-tip, 8+ games): passed vs placed by foul class, with a minutes control |
| `a7_pipeline_tag_audit.json` | 1 | Production post-mortem `foul_trouble` sub-tag compared with play-by-play foul states on 416 unique missed NBA player legs |
| `a8_miss_tags.json` | 3 | Proposed miss tags (`FOUL_BENCH`, `FOUL_OUT_NO_SHORT`, `FOUL_NO_LOSS`, `MIN_SHORT_NO_FOUL`, `OTHER`) on placed misses and hits |
| `a9_dec26_replay.jsonl` | 5 | Dec 26 ticket drop replay (38 tickets) |
| `a10_prot_lead_chrono.json` | 1 | Chronological check of the *PROT YES foul-class lead. The shift is fit on Dec 21 and tested on Dec 25 and the Dec 26 forward day (Brier) |
| `ledger_entry_cla425.json` | 1 | Multiple-testing ledger entry (every tested version) |
| `cla425_foul_pm.py` | — | Python port of the tagger, the shadow row and the ticket lint. **Never executed** |

## Programs (as run)

E1 placed-leg panel (`p425.jsonl`). The name key is the first initial plus the surname letters, with suffixes dropped, keyed on the slate date. On the ticker side, the team prefix is stripped (length 3, then 2, then 4) and only unique candidates are accepted:
```
cat R/CLA-236_scripts/stage_b_asof.jsonl R/CLA-417_scripts/t_la.jsonl | jq -s -c 'def nk: ascii_downcase | gsub("[^a-z ]";"") | split(" ") | map(select(length>0 and . != "jr" and . != "sr" and . != "ii" and . != "iii" and . != "iv")); (map(select(has("a") and (.tg != 1)))) as $H | (reduce $H[] as $r ({}; ($r.nm|nk) as $w | ($w[0][0:1] + ($w[1:]|join(""))) as $k1 | ($w[0][0:1] + ($w|last)) as $k2 | .[$r.slate + "|" + $k1] += [$r.id] | (if $k2 != $k1 then .[$r.slate + "|" + $k2] += [$r.id] else . end))) as $NI | (reduce $H[] as $r ({}; .[$r.slate + "|" + $r.id] = $r)) as $B | map(select(.src=="la" and (.tkr|test("^KXNBA(PTS|REB|AST|3PT|PRA|STL|BLK)")) and (.res=="hit" or .res=="miss") and .ask != null)) | group_by(.dt + .tkr + .side) | map(.[0] + {ntk:length, sole:(map(select(.nmiss==1 and .res=="miss"))|length)}) | map(. as $l | ($l.tkr|split("-")) as $p | ($p[2] | gsub("[0-9]";"") | ascii_downcase) as $s | ([3,2,4] | map(. as $n | ($NI[$l.dt + "|" + $s[$n:]] // []) | unique) | map(select(length==1)) | first // null) as $cand | (if $l.pid != null and $B[$l.dt + "|" + $l.pid] != null then $l.pid elif $cand != null then $cand[0] else null end) as $id | ($B[$l.dt + "|" + ($id // "x")]) as $r | {dt, tkr, side, prot, ask, y:(if .res=="hit" then 1 else 0 end), act, ser:($p[0]|sub("PROT";"")), k:($p|last|tonumber? // null), ntk, sole, g:$p[1], m:($r != null), via:(if $r == null then null elif ($l.pid != null and $B[$l.dt + "|" + $l.pid] != null) then "pid" else "name" end), id:$id, nm:($r.nm // .nm), pos:$r.pos, st:$r.st, min:$r.min, pts:$r.pts, reb:$r.reb, ast:$r.ast, pf:$r.pf, q:$r.q, ev:$r.ev, o120:$r.o120, bsec:$r.bsec, ot:$r.ot, n:$r.a.n, b10:$r.a.b10, ftr:$r.a.ftr, pft:$r.a.pft, pf36:$r.a.pf36, p5r:$r.a.p5r, pullr:$r.a.pullr, ntr:$r.a.ntr, bc:$r.a.bc, nbc:$r.a.nbc, L:$r.a.L, On:$r.O.n, Ofd:$r.O.fd, Opf:$r.O.pf, Tn:$r.T.n, Tfd:$r.T.fd, Tpf:$r.T.pf, ldt:$r.a.ldt}) | .[]' > R/CLA-425_scripts/p425.jsonl
```

V1 join validation. The box stat for the market is set against the rung and compared with the graded outcome: name route 232 of 232 consistent; id route 1,259 of 1,262:
```
jq -s -c 'map(select(.m)) | map(. as $l | (if .ser=="KXNBAREB" then .reb elif .ser=="KXNBAPTS" then .pts elif .ser=="KXNBAAST" then .ast elif .ser=="KXNBAPRA" then (.pts+.reb+.ast) else null end) as $v | {via, act, v:$v, y, k, side, ok:(if $v == null or .k == null then null else (((($v >= .k) and .side=="yes") or (($v < .k) and .side=="no")) == (.y==1)) end)}) | group_by(.via) | map({via:.[0].via, n:length, ok_n:(map(select(.ok != null))|length), ok:(map(select(.ok == true))|length)})' R/CLA-425_scripts/p425.jsonl
```

A1 realised-state inventory (report section 2.2):
```
jq -s -c 'def r(x): (x*1000|round)/1000; def cls: if .prot and .side=="yes" then "PYES" elif .side=="yes" then "SYES" else "SNO" end; def fs: (.ev.f or .ev.q3 or .ev.p5); def blk($A): ($A|length) as $n | {n:$n, miss:($A|map(select(.y==0))|length), mr:(if $n>0 then r($A|map(1-.y)|add/$n) else null end), ask:(if $n>0 then r($A|map(.ask)|add/$n) else null end)}; map(select(.m and .min != null and .min > 0)) | (group_by(cls) + [.]) | map((.[0]|cls) as $c | (if length > 1500 then "ALL" else $c end) as $lab | blk(map(select(.ev.f))) as $E | blk(map(select(.ev.f|not))) as $N | blk(map(select(fs))) as $E2 | blk(map(select(fs|not))) as $N2 | {cls:$lab, n:length, miss:(map(select(.y==0))|length), ev_f:$E, no_f:$N, excess_f:(if $N.n>0 then r($E.miss - $E.n*$N.miss/$N.n) else null end), any_fs:$E2, no_fs:$N2, excess_fs:(if $N2.n>0 then r($E2.miss - $E2.n*$N2.miss/$N2.n) else null end), fo:(map(select(.ev.fo))|{n:length, miss:(map(select(.y==0))|length)}), q3:(map(select(.ev.q3))|{n:length, miss:(map(select(.y==0))|length)})})' R/CLA-425_scripts/p425.jsonl
```

A3 frozen flags on placed legs (`a3_flags_placed.jsonl`). The flag definitions are CLA-236 section 2.3, unchanged:
```
jq -s -c 'def r(x): (x*1000|round)/1000; def cls: if .prot and .side=="yes" then "PYES" elif .side=="yes" then "SYES" else "SNO" end; def gap: (length) as $n | if $n == 0 then {n:0} else ((map(.y - .ask)|add)/$n) as $m | (group_by(.g) | map((map(.y - .ask)|add) - length*$m)) as $d | {n:$n, miss:(map(select(.y==0))|length), hit:r(map(.y)|add/$n), ask:r(map(.ask)|add/$n), gap_pp:((($m*1000)|round)/10), se_pp:(((($d|map(.*.)|add)|sqrt)/$n*1000|round)/10), tk_miss:(map(select(.y==0)|.ntk)|add // 0), tk_hit:(map(select(.y==1)|.ntk)|add // 0), sole:(map(.sole)|add)} end; def fl($q): if $q=="FT_HI" then (.n>=8 and .ftr>=0.15) elif $q=="FT_LO" then (.n>=8 and .ftr<0.08) elif $q=="BIG_FT_HI" then (.n>=8 and .ftr>=0.15 and .pos=="C") elif $q=="PF36_HI" then (.n>=8 and .pf36>=3.5) elif $q=="P5_HI" then (.n>=8 and .p5r>=0.12) elif $q=="LEASH_SHORT" then (.ntr>=3 and .pullr>=0.85) elif $q=="BENCH_COST_HI" then (.nbc>=3 and .bc<=-3) elif $q=="OPP_DRAW_HI" then (.On>=5 and .Ofd != null and .Ofd >= 240*.L + 1.5) elif $q=="WHISTLE_HI" then (.Tn>=5 and .On>=5 and .Tpf != null and .Opf != null and (((.Tpf + .Tfd + .Opf + .Ofd)/2) - 480*.L) >= 1.5) elif $q=="PFT17" then (.n>=8 and .pft>=0.17) else false end; map(select(.m)) as $J | ["FT_HI","FT_LO","BIG_FT_HI","PF36_HI","P5_HI","LEASH_SHORT","BENCH_COST_HI","OPP_DRAW_HI","WHISTLE_HI","PFT17"][] as $q | ["PYES","SYES","SNO"][] as $c | ($J|map(select(cls==$c))) as $P | {q:$q, c:$c, f:($P|map(select(fl($q)))|gap), rest:($P|map(select(fl($q)|not))|gap)} | {q, c, fn:.f.n, fmiss:.f.miss, fhit:.f.hit, fask:.f.ask, fgap:.f.gap_pp, fse:.f.se_pp, rn:.rest.n, rgap:.rest.gap_pp, rse:.rest.se_pp, ftk_miss:.f.tk_miss, ftk_hit:.f.tk_hit, fsole:.f.sole}' R/CLA-425_scripts/p425.jsonl
```

A3b *PROT YES decomposition by series, protected-ask band, date and position; A3c within minutes buckets (`b10` < 26, 26–32, 32+); A3d player-level clustering (unique players, players with every leg hit). Each uses the `gap` helper above over `map(select(.m and .prot and .side=="yes"))` and groups on the named field. See report section 4.2.

A4 ticket drop replay (`a4_ticket_replay.jsonl`). The multiplier is 1 / (product of remaining asks). This approximates the Kalshi combo price:
```
cat R/CLA-425_scripts/p425.jsonl R/CLA-417_scripts/t_la.jsonl | jq -s -c 'def fs: (.ev.f or .ev.q3 or .ev.p5); def fl($q): if $q=="FT_HI_YES" then (.side=="yes" and .n>=8 and .ftr>=0.15) elif $q=="PFT17_YES" then (.side=="yes" and .n>=8 and .pft>=0.17) elif $q=="P5_HI_YES" then (.side=="yes" and .n>=8 and .p5r>=0.12) elif $q=="LEASH_YES" then (.side=="yes" and .ntr>=3 and .pullr>=0.85) elif $q=="FT_LO_PYES" then (.prot and .side=="yes" and .n>=8 and .ftr<0.08) elif $q=="ORACLE_F_MISS" then (.ev.f and .y==0) elif $q=="ORACLE_FS_MISS" then (fs and .y==0) elif $q=="ORACLE_F_ALL" then (.ev.f == true) else false end; (map(select(has("via") and .m)) | reduce .[] as $p ({}; .[$p.dt + "|" + $p.tkr + "|" + $p.side] = $p)) as $P | map(select(has("nmiss") and (.res=="hit" or .res=="miss" or .res=="void"))) | group_by(.dt + "|" + .tag) as $T | ["NONE","FT_HI_YES","PFT17_YES","P5_HI_YES","LEASH_YES","FT_LO_PYES","ORACLE_F_MISS","ORACLE_FS_MISS","ORACLE_F_ALL"][] as $q | [$T[] | . as $legs | ($legs | map(. as $l | ($P[$l.dt + "|" + $l.tkr + "|" + $l.side]) as $p | . + {drop:(if $p == null or $q == "NONE" then false else ($p | fl($q)) end)})) as $L | {dt:$L[0].dt, tag:$L[0].tag, nba:($L|map(select(.tkr|test("^KXNBA")))|length), base_miss:($L|map(select(.res=="miss"))|length), new_miss:($L|map(select(.res=="miss" and (.drop|not)))|length), dropped:($L|map(select(.drop))|length), dropped_hits:($L|map(select(.drop and .res=="hit"))|length), m0:($L|map(select(.res != "void") | select(.ask != null and .ask > 0) | .ask)|reduce .[] as $a (1; . / $a)), m1:($L|map(select(.drop|not) | select(.res != "void") | select(.ask != null and .ask > 0) | .ask)|reduce .[] as $a (1; . / $a))}] as $R | {rule:$q, tickets:($R|length), nba_tickets:($R|map(select(.nba>0))|length), wins:($R|map(select(.new_miss==0))|length), flips:($R|map(select(.base_miss>0 and .new_miss==0))|length), flip_tags:($R|map(select(.base_miss>0 and .new_miss==0)|.dt + " " + .tag + " m0=" + (.m0|round|tostring) + " m1=" + (.m1|round|tostring))), tickets_touched:($R|map(select(.dropped>0))|length), dropped_legs:($R|map(.dropped)|add), dropped_hits:($R|map(.dropped_hits)|add), miss_removed:($R|map(.base_miss - .new_miss)|add)}'
```

A5 Dec 26 forward day (`a5_dec26_flags.json`). Run `cat R/CLA-236_scripts/fwd26_asof.jsonl R/CLA-236_scripts/fwd26_legs.jsonl | jq -s -c '…'` with the `gap` helper. The lookup is `$A` = as-of row by `id` (`select(.tg==1)`). Classes are `hi`: `n>=8 and ftr>=0.15`, `lo`: `ftr<0.08`, and `p17`: `pft>=0.17`. Only the two CLA-236 files are read.

A6 tracker passed vs placed (`a6_tracker_passed.json`): `cat R/CLA-425_scripts/p425.jsonl R/CLA-236_scripts/legs236.jsonl | jq -s -c '…'`. The filter is `.m and .pretip`, ask ≥ 0.85, width under 5c in integer cents, and `.p.a.n >= 8`. A leg counts as placed when its key `sd|tk|side` is in `p425`. SE is clustered by date.

A7 production tag audit (`a7_pipeline_tag_audit.json`): the E1 name join applied to `counterfactuals_all.jsonl` rows with `type=="missed_leg"`, `sport=="nba"`, `platform=="kalshi"` and a player-prop ticker, deduped on `[date, ticker, side]`. `tag` = `sub_tags` contains `foul_trouble`.

A8 miss tags (`a8_miss_tags.json`). `fs` = `ev.f or ev.q3 or ev.p5`; `ms` = `min < 0.8 × b10`. The tags are tested in this order: `FOUL_BENCH` (fs and ms), `FOUL_OUT_NO_SHORT` (`ev.fo`), `FOUL_NO_LOSS` (fs), `MIN_SHORT_NO_FOUL` (ms), `OTHER`.

A9 Dec 26 ticket replay (`a9_dec26_replay.jsonl`): A4's replay over `R/CLA-417_scripts/t_d26.jsonl`, with features from `fwd26_legs` + `fwd26_asof` keyed `tkr|side`.

A10 chronological *PROT check (`a10_prot_lead_chrono.json`). The class shifts (hi / mid / lo mean of `y − ask`) are fit on Dec 21 and added to the ask on Dec 25 and Dec 26, capped at 0.999. Brier is compared against the ask alone. The Dec 26 rows must be selected with `has("n_tk")`. A first draft selected them with `has("ser")`, which also matched `p425` rows; that contaminated output was discarded and never reported.

Dabble check: `cat R/CLA-236_scripts/stage_b_asof.jsonl R/CLA-055_scripts/legs_graded.jsonl | jq -s -c '…'`. The join is `event_id + letters-only player name`, restricted to NBA rows with non-null `p`, `pm` and `hit`. Gaps are measured against `pm`.

Team-line whistle check: the game whistle index is `(Tpf + Tfd + Opf + Ofd)/2 − 480·L`, taken from any matched player row with the same `dt` + ticker game segment. It is applied to the unique placed `KXNBA(TOTAL|SPREAD|TEAMTOTAL|GAME)` legs.

## Traps found

- `research/loss_autopsy/pm_counterfactual.py:46` adds the `foul_trouble` sub-tag when box fouls are 5+ (on either side) and files it under root cause `ref_goalie_pace`. Of 31 YES misses with real early foul trouble, it tagged 3. Of the 29 rows it did tag, 22 had no early trouble, and 12 were NO ceilings, where fouls work in the leg's favour (report section 6).
- In jq, an object shorthand such as `{id}` reads the input's `.id`, not a `$id` variable bound earlier. The first E1 build wrote null ids for every name-route row and was rebuilt with `id:$id`.
- Placed *PROT legs with a box row exist on only two slates (Dec 21: 248 legs; Dec 25: 30). Dec 22–23 have no box on disk. Any *PROT result here is effectively one slate.
- In this data world, rosters differ from real life (for example, LeBron James appears on PHI). Join on ids or on the ticker name key, never on a hand-typed roster.
