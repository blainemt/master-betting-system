# CLA-650 scripts: live and sharp-market integration of "Not found"

These files support `../cla-650_live_and_sharp_market_integration_not_found.md`. Written by Claude Architect worker 5 on 2026-12-28.

- Every pass ran as a one-line inline `jq` program with absolute paths. `python3` needed approval in this runner, so `cla650_found_live_gate.py` is an **unexecuted** stdlib prototype. Its `__main__` block holds two assertions taken from the Dec 28 pool cases.
- No SQLite database, network call, order or RFQ was used. The inputs are earlier extracts that hold only Dec 3–26 placed legs. `data/prewarm_pool/latest_pool.json` was read for field coverage only.
- `R` below stands for `/workspace/master-betting/research/claude_architect/reports`. The commands that ran used full paths.

## Files

| File | What |
|---|---|
| `j650.jsonl` | 10,953 placed legs: CLA-557 flags + `lead` (CLA-641 tl_lead) + pre-placement quote state (CLA-641 pl_join) + tracker path and ESPN labels (CLA-644 j644) |
| `p1_phase_flag.json` | Phase × flag cells against p2 and against the as-of base |
| `p2_steam_age_nf.json` | 60-min steam, quote age and post-placement drift × flag |
| `p3_live_ft.json` | In-play `fT` stratified test, by sport, flagged composition |
| `p4_wf_offset.json` | Walk-forward flag × phase offset, Brier |
| `p5_coverage_cal.json` | Evidence coverage by sport × phase; calibration by price band × flag |
| `multiple_testing_ledger.jsonl` | 69 tests, 0 promotions |
| `cla650_found_live_gate.py` | Shadow gate `cla650.found_live.v1` (not executed) |

## Programs (as run)

Join:
```
cat R/CLA-641_scripts/tl_lead.jsonl R/CLA-641_scripts/pl_join.jsonl R/CLA-644_scripts/j644.jsonl R/CLA-557_scripts/rows557b.jsonl | jq -c -n 'reduce inputs as $r ({T:{},P:{},S:{},R:[]}; if ($r|has("ticket")) then .R += [$r] elif ($r|has("n_own")) then .S[$r.t+":"+$r.sd] = {fm:$r.fm,hm:$r.hm,lm:$r.lm,fh:$r.fh,hh:$r.hh,lw:$r.lw,fi:$r.fi,hi:$r.hi,li:$r.li,hz:$r.hz,tier:$r.tier} elif ($r|has("nq")) then .P[($r.tk|split("-")[1])+"|"+$r.m+"|"+$r.s] = {nq:$r.nq,age:$r.age,mnow:$r.mnow,wnow:$r.wnow,m60:$r.m60,mfirst:$r.mfirst,mlast:$r.mlast,tlast:$r.tlast,plead:$r.lead} elif ($r|has("prot")) then .T[($r.tk|split("-")[1])+"|"+$r.m+"|"+$r.s] = $r.lead else . end) | . as $A | $A.R[] | (.ticket+"|"+.tk+"|"+.sd) as $k | . + {lead:$A.T[$k]} + ($A.P[$k] // {}) + ($A.S[.tk+":"+.sd] // {}) | del(.a_aud,.ta,.tb,.tcp,.pl,.stat)' > R/CLA-650_scripts/j650.jsonl
```
Dispatch order matters. `rows557b` rows have `ticket`. `j644` rows have `n_own`. `pl_join` rows have `nq`. `tl_lead` rows have `prot`, and `pl_join` lacks it.

Shared cell helper (P1–P3): game-clustered mean residual.
```
def cl(f): (length) as $n | if $n==0 then null else (map(f)|add/$n) as $m | (group_by(.game)|map((map(f)|add) - (length*$m))|map(.*.)|add|sqrt/$n) as $se | {n:$n, g:(map(.game)|unique|length), hit:((map(.y)|add/$n)*1000|round/10), r:($m*1000|round/10), se:($se*1000|round/10)} end;
```

P1 phase function: `def ph: if .lead==null then "UNK" elif .lead>360 then "P1_gt6h" elif .lead>60 then "P2_1to6h" elif .lead>0 then "P3_0to1h" elif .lead>=-20 then "L1_0to20" else "L2_gt20" end;`. Filter `np>29 and lead!=null`. Groups: all, `[flag, ph]` for fA/fF/fM/fT, and `[pp==false, ph]`. Each group reports `vb = cl(.y-.base)` and `vp = (map(select(.p2!=null))|cl(.y-.p2))`.

P2: filter `np>29 and p2!=null`, and legs with `nq>0` for steam and age. `nf = fA or fF or fM`. Steam is `mnow−m60`, binned at ±0.03. Age is binned at 90 min. Post-drift (pregame legs) is `lm−p2`, binned at ±0.04, grouped by `fT`.

P3: in-play legs (`lead<=0`). Within `d|sport|cls` strata the estimate is flagged minus unflagged, with weight `n1·n0/(n1+n0)` and variance `w²·p(1−p)(1/n1+1/n0)`.

P4 walk-forward:
```
jq -s -c 'def clip: if .<0.01 then 0.01 elif .>0.99 then 0.99 else . end; def live: (.lead!=null and .lead<=0); def fl($f): if $f=="any" then (.fA or .fF or .fM or .fT) else .[$f] end; map(select(.np>29 and .p2!=null and .lead!=null)) as $A | ["2026-12-16",...,"2026-12-26"] as $D | [["fA","fF","fM","fT","any"][] as $f | [true,false][] as $lv | {f:$f, live:$lv, rows:[ $D[] as $d | ($A|map(select(.d<$d and fl($f) and (live==$lv)))) as $tr | ($tr|length) as $nt | (if $nt>0 then ($tr|map(.y-.p2)|add) else 0 end) as $s | ($s/($nt+50)) as $off | $A[] | select(.d==$d and fl($f) and (live==$lv)) | {game, d, y, p:.p2, q:((.p2+$off)|clip), off:$off} ]} | ... ΔBrier = mean[(y−p)² − (y−q)²], game-clustered SE ]'
```
The date list contains every date from Dec 16 to Dec 26.

P5: coverage percentages by `[sport, PRE|LIVE|UNK]`, plus calibration by 5¢ band of `p2` × `nf = fA or fF or fM or fT`.

## Check values

- j650: 10,953 rows, 8,643 with lead, 1,140 in play, 4,453 with a pre-placement quote, 4,224 with a tracker path.
- P3 stratified: 15 strata, 181/343 legs, +3.1 pp, SE 3.5.
- P4 any × pregame: n 2,242, Brier 0.1200 → 0.1212.
