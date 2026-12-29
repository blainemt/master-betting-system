# CLA-429 scripts and extracts (NHL-02 opponent shot-blocking: failure-mode / post-mortem)

All numbers in the report came from inline `jq` passes run from the repo root (the parallel runner refuses `python3`, `jq -f` and `cd … >` redirects). No SQLite database was opened. Every game is dated Dec 26, 2026 or earlier; Dec 27+ results were not read.

## Files

| File | Rows | Content |
|---|---|---|
| `td429.jsonl` | 2,641 | As-of defence per (date, team) copied from `CLA-240_scripts/stage_b_asof.jsonl` `k=="td"`: `idx` (K 600), `ic` (K 1200), `iev`, `il10`, `sfa` (shots-allowed), `afa`, `n` (prior play-by-play games). Strictly prior dates. |
| `gm429.jsonl` | 493 | Box games Oct 16 to Dec 26 from `CLA-240_scripts/box_lite.jsonl`: score, start (UTC), per-team blocks and points. |
| `pl429.jsonl` | 391 | First placement epoch per combo ticket from `research/loss_autopsy/legs_all.jsonl` (`placed`) and `data/real_kalshi_combos.jsonl` (`placed`/`placed_at`/`placed_pt`/`created_time`, four formats normalised). |
| `legs429.jsonl` | 3,754 | Every NHL ticket-leg on the 568 graded tickets of `CLA-295_scripts/full_audit_graded.jsonl` (259 tickets carry NHL legs): ticket, slate, ticket leg count, ticket misses (all sports), series, side, ask (`a`; the audit `m` equals `a` on every row), outcome, game date, teams, leg team and opponent, opponent as-of defence `od`, both teams' K-1200 index (`da`, `dh`), box game `g`, placement epoch `pe`. |
| `res_inventory.json` | | A1 failure inventory by series/side and timing; top reused legs. |
| `res_panels.json` | | L1 unique placed legs by series × side × block label, S1, double sorts by shots allowed, 85c+/90c+ bands (game-clustered). |
| `res_wf.json` | | WF1 expanding-date walk-forward shift for flagged cells. |
| `res_counterfactual.json` | | T1 two-sided ticket counterfactuals for vetoes A–G. |
| `res_mechanism.json` | | M1 as-of index vs realised blocks and own goals; points NO by own goals and realised opponent blocks. |
| `res_ptsno_decomp.json` | | M2 points NO by own-goal bucket × label and date block × label. |
| `res_waves.json` | | W1 same-team stacks within tickets; killer team-games. |
| `res_caps.json` | | C1 within-ticket same-team caps. |
| `res_wave_totals.json` | | W2 cross-ticket wave share per team-game cluster; totals by game block index. |
| `res_calib.json` | | CAL1 calibration by ask band × label; pregame-only cells. |
| `res_miss_attr.json` | | PM1 miss attribution for player NO misses. |
| `res_universe.json` | | U1 tracked Kalshi points NO legs (CLA-240 `kl240.jsonl`, Dec 3–26) placed vs passed, by label and band (mid = (ask+bid)/2). |
| `cla429_block_postmortem.py` | | Python port of the pre-bet shadow fields, R2 wave lint and post-mortem class, with `--selftest`. **Never executed** (python3 refused in this runner). |

## Build program for `legs429.jsonl` (exact text that ran, one line)

```
cat research/claude_architect/reports/CLA-429_scripts/td429.jsonl research/claude_architect/reports/CLA-429_scripts/gm429.jsonl research/claude_architect/reports/CLA-429_scripts/pl429.jsonl research/claude_architect/reports/CLA-295_scripts/full_audit_graded.jsonl | jq -n -c 'def mp(k): ({"LA":"LAK","NJ":"NJD","SJ":"SJS","TB":"TBL"}[k] // k); def gdate(g): "20"+g[0:2]+"-"+({"SEP":"09","OCT":"10","NOV":"11","DEC":"12"}[g[2:5]])+"-"+g[5:7]; ["ANA","BOS","BUF","CAR","CBJ","CGY","CHI","COL","DAL","DET","EDM","FLA","LA","MIN","MTL","NJ","NSH","NYI","NYR","OTT","PHI","PIT","SEA","SJ","STL","TB","TOR","UTA","VAN","VGK","WPG","WSH"] as $C | reduce inputs as $r ({td:{},gm:{},pl:{},tk:[]}; if $r.src=="td" then .td[$r.d+"|"+$r.t]=$r elif $r.src=="gm" then .gm[$r.d+"|"+([$r.h,$r.a]|sort|join("|"))]=$r elif $r.src=="pl" then .pl[$r.c]=$r.e elif ($r.schema // "")|startswith("cla295") then .tk += [$r] else . end) | . as $S | $S.tk[] | . as $T | ([.legs[]|select(.o=="miss")]|length) as $nm | ([.legs[]|select(.sp=="nhl")]|length) as $nn | select($nn>0) | .legs[] | select(.sp=="nhl") | . as $L | (.gk[7:]) as $rest | (first($C[] as $c | select(($rest|startswith($c)) and ($C|any(. == $rest[($c|length):]))) | [$c, $rest[($c|length):]]) // null) as $pr | select($pr != null) | gdate(.gk) as $gd | (($L.t|split("-"))[2] // "") as $s2 | (($L.t|split("-"))[0]) as $ser | (if $ser=="KXNHLTOTAL" then null else first($pr|sort_by(-length)[] as $c | select($s2|startswith($c)) | $c) end) as $k | (if $k==null then null else mp($k) end) as $tm | ([mp($pr[0]), mp($pr[1])]) as $tt | (if $tm==null then null else ($tt|map(select(. != $tm))[0]) end) as $opp | ($S.gm[$gd+"|"+($tt|sort|join("|"))]) as $g | {tk:$T.ticket, sd:$T.slate_date, nl:$T.n_legs, nm:$nm, nn:$nn, won:($nm==0), t:$L.t, ser:$ser, side:$L.sd, cls:$L.cls, st:$L.st, rung:$L.rung, a:$L.a, m:$L.m, o:$L.o, gd:$gd, aw:$tt[0], hm:$tt[1], tm:$tm, opp:$opp, od:(if $opp==null then null else ($S.td[$gd+"|"+$opp] // null | if .==null then null else {idx,ic,iev,il10,sfa,afa,n} end) end), da:($S.td[$gd+"|"+$tt[0]].ic // null), dh:($S.td[$gd+"|"+$tt[1]].ic // null), g:(if $g==null then null else {hg:$g.hg, ag:$g.ag, h:$g.h, start:($g.start|fromdateiso8601), blk:$g.blk} end), pe:($S.pl[$T.ticket] // null)}' > research/claude_architect/reports/CLA-429_scripts/legs429.jsonl
```

## Analysis passes

Each `res_*.json` was produced by one inline `jq -s -c '…' legs429.jsonl > res_*.json` pass (`res_universe.json` also reads `CLA-240_scripts/kl240.jsonl` through a `cat … | jq -n 'reduce inputs …'` join). Only the build program above is saved verbatim. The analysis passes are fully specified by the definitions below and the field names in each result file, so they can be re-derived in one pass each. Common definitions used in all of them:

- Outcome `y = 1` if `o == "hit"`, `0` if `"miss"`; voids dropped.
- Block label (frozen CLA-150 cuts on the K-600 index): `low` `idx < 0.981`, `high` `idx >= 1.027`, else `mid`. S1 `leaky_low_block`: `idx < 0.981 and sfa >= 1.020`.
- Unique legs: `group_by(.t)`, first row's outcome, mean ask across tickets.
- Game cluster: `gd + aw + hm`. Clustered SE: `sqrt(sum_g (R_g − n_g·mu)^2) / N` over residuals `y − ask`.
- Pregame: placement epoch `pe` < box `start` epoch; unknown when either is missing.
- Walk-forward shift (CLA-240 rule): for each test date, `logit((hits+2)/(n+4)) − logit(mean ask)` over flagged legs on strictly earlier dates, zero until 20 exist; applied as `p = expit(logit(ask) + shift)`.
