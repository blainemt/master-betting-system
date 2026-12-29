# CLA-436 scripts and extracts (NHL-09 offensive-zone start: failure-mode / post-mortem)

All numbers in the report came from inline `jq` passes run from the repo root, December 27, 2026, 10:16–10:50 PM PT. No SQLite database was opened. No game dated December 27, 2026 or later was read. The Python port (`cla436_ozs_postmortem.py`) was **not executed**: the runner allowed `python3 --version` but refused running the script.

## Build programs (exact text that ran, one line each)

### `boxtok.json` (ticker token → player id from box scores)

```
cat research/nhl/cos050_cos051_2026-12-22/phys/box/*.json | jq -c '. as $g | (["awayTeam","homeTeam"][]) as $s | $g[$s].abbrev as $tm | ($g.playerByGameStats[$s] | ((.forwards // []) + (.defense // []))[]) | {tm:$tm, p:.playerId, nm:.name.default, no:.sweaterNumber}' | jq -s -c 'def fold: <Latin-1/Latin-A accent fold to ASCII, then ascii_upcase | gsub("[^A-Z]"; "")>; unique_by(.tm, .p, .no) | map({key: (.tm + ((.nm|split(". "))[0][0:1]|fold) + ((.nm|split(". ")|.[1:]|join(" "))|fold) + (.no|tostring)), value: .p}) | from_entries' > research/claude_architect/reports/CLA-436_scripts/boxtok.json
```

The accent fold maps code points 192–255 plus Č/č, Š/š, Ž/ž, Ě/ě, Ř/ř, Ď/ď, Ł/ł to their ASCII base letters. At join time, keys starting `LAK`, `NJD`, `SJS` and `TBL` are duplicated as `LA`, `NJ`, `SJ` and `TB`, the Kalshi codes.

### `legs436.jsonl`

```
cat CLA-436_scripts/boxtok.json CLA-247_scripts/kl247_hist.jsonl CLA-247_scripts/kl247_dec26.jsonl CLA-247_scripts/idx247.jsonl CLA-157_scripts/gm157.jsonl CLA-247_scripts/state247_20261226.jsonl CLA-429_scripts/legs429.jsonl | jq -n -c 'def terc($i): if $i == null then null elif $i < -0.033 then 0 elif $i < 0.057 then 1 else 2 end; input as $B | ($B | to_entries | map(.key |= (sub("^LAK";"LA") | sub("^NJD";"NJ") | sub("^SJS";"SJ") | sub("^TBL";"TB"))) | from_entries) as $B2 | reduce inputs as $r ({tok:($B + $B2), ix:{}, gm:{}, ts:{}, L:[]}; if $r.tk != null then .L += [$r] elif $r.k != null and $r.p != null then .tok[($r.k|split("-")[2])] = $r.p elif $r.gid != null then .gm[$r.d+"|"+$r.h+"|"+$r.a] = $r elif $r.row == "team" then .ts[$r.team] = $r.oz_share elif $r.i != null and $r.p != null then .ix[($r.p|tostring)] += [[$r.d, $r.i, $r.pg, $r.T, $r.R]] else . end) | . as $S | $S.L[] | . as $L | (if (.ser|test("PTS|AST|GOAL|SOG")) then (.t|split("-")[2]) else null end) as $tok | (if $tok == null then null else $S.tok[$tok] end) as $p | (if $p == null then null else ($S.ix[($p|tostring)] // []) end) as $rows | (if $rows == null then null else ((($rows|map(select(.[0] == $L.gd)))[0]) // null) end) as $same | (if $rows == null or $same != null then null else ([$rows[] | select(.[0] < $L.gd)] | sort_by(.[0]) | last) end) as $prev | ($same // $prev) as $use | ($S.gm[$L.gd+"|"+$L.hm+"|"+$L.aw]) as $g | (if $g != null and $g.toz != null and $g.ooz != null then ($g.toz - $g.ooz) elif $L.gd > "2026-12-22" and $S.ts[$L.hm] != null and $S.ts[$L.aw] != null then ($S.ts[$L.hm] - $S.ts[$L.aw]) else null end) as $eh | $L + {tok:$tok, p:$p, zi:(if $use == null then null else $use[1] end), zt:(if $use == null then null else terc($use[1]) end), pg:(if $use == null then null else $use[2] end), ztm:(if $use == null then null else $use[3] end), zst:(if $tok == null then "GAME" elif $p == null then "NO_TOKEN" elif $use == null then "NO_IDX" elif $same != null then "SAME" else "STALE" end), zR:(if $same == null then null else $same[4] end), eh:$eh, te:(if $eh == null or $L.tm == null then null elif $L.tm == $L.hm then $eh else (0 - $eh) end)}' > CLA-436_scripts/legs436.jsonl
```

(Paths shortened here. Each one is `research/claude_architect/reports/...`.)

### `tk436.jsonl`, `cost436.jsonl`

```
jq -c 'select(.legs != null) | {tk:.ticket, sd:.slate_date, stake:.stake_usd, res:.result, nl:.n_legs, pa:(reduce (.legs[] | select(.o != "void") | (.a // .m // null)) as $a (1; if $a == null then . else . * $a end)), napx:([.legs[]|select(.o != "void" and .a == null)]|length), nmiss:([.legs[]|select(.o=="miss")]|length), nvoid:([.legs[]|select(.o=="void")]|length), nhl:([.legs[]|select(.sp=="nhl")]|length)}' research/claude_architect/reports/CLA-295_scripts/full_audit_graded.jsonl > .../tk436.jsonl
grep -h "KXMVE" data/real_kalshi_combos.jsonl | jq -c 'select(.market_ticker != null or .ticker != null) | {tk:(.market_ticker // .ticker), cost:((.actual_allin_cost // .cost // .cost_dollars // 0)|tonumber? // 0), pay:((.contracts // 0)|tonumber? // 0)}' | jq -s -c 'group_by(.tk) | map({tk:.[0].tk, cost:(map(.cost)|max), pay:(map(.pay)|max)}) | .[]' > .../cost436.jsonl
```

`stake_usd` in the audit file is 0.00 on every row, so the ledger cost is used instead.

## Common definitions in the analysis passes

- Outcome `y = 1` if `o == "hit"`, `0` if `"miss"`; voids are dropped. Legs with a null ask are dropped from leg-level cells.
- Unique legs: `group_by(.t)`, first row's fields, ask averaged across tickets.
- Game cluster: `gd + aw + hm`. Clustered SE: `sqrt(Σ_g (R_g − n_g·(hit − ask))²) / N` with `R_g = Σ (y − a)`.
- Tier: 0 if `zi < −0.033`, 1 if `< 0.057`, else 2.
- Needed edge (team legs): `te` for YES, `−te` for NO. Labels use ±0.03.
- Date blocks: Oct–Nov; Dec 1–9; Dec 10–21; Dec 22–26.
- Walk-forward: as in report §5.2 (`(hits+2)/(n+4)` logit shift, needing 20 prior legs on strictly earlier dates).
- Counterfactual: as in report §8 (replacement leg hits with probability equal to the flagged leg's ask; a null ask is imputed as 0.90).
- Post-mortem class: report §13 (needs ≥ 5 realised end-zone credits from `idx247` `R`).

## Result files

| File | Report section |
|---|---|
| `res_A_tier_panels.json` | §4.1 (ticket-leg and unique-leg panels) |
| `res_B_pooled_no.json` | §4.2, §4.3 |
| `res_C_mechanism.json` | §7 sensitivity (≥ 3 credits, includes unpriced legs) |
| `res_D_game_edge.json` | §6 |
| `res_E_counterfactual.json` | §3 totals, §8 |
| `res_F_walkforward.json` | §5.2 |
| `res_G_universe.json` | §9 |
| `res_H_miss_attr.json` | §7 main |
| `res_I_dabble.json`, `res_J_dabble_wf.json` | §11 |
| `res_K_near_miss.json` | §10 |
| `res_L_calibration.json` | §5.1 |
| `shadow_cla436_legs.jsonl` | §13 (jq equivalent of `annotate`) |

## Traps found

- 440 of 3,121 placed player ticket-legs (mostly `KXNHLGOAL`) have tokens absent from the `KXNHLPTS` tracker map. Use the box-score map (team + initial + folded surname + jersey, Kalshi team codes). It covers 427; 13 remain unmapped.
- In jq, a `def f($x)` argument is evaluated against the caller's input. For a row filter, use `def f(x)` with `select(x)`.
- `stake_usd` in `full_audit_graded.jsonl` is always 0.00. The ledger `payout` is 0 on lost tickets, so use `contracts` for the potential payout.
- One Oct 15 spread NO leg has no ask (`a` null). V5's only rescued ticket rests on the 0.90 imputation.
