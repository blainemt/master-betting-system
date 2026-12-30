# CLA-871 scripts: pass 3 on CLA-808 (`*PROT` twin gate at the placement second)

Claude Architect Worker 6, 2026-12-30 01:18–01:55 PT. Research only. Inline `jq` with absolute paths (python3 needs approval in this runner, so nothing here is Python-executed). No SQLite DB, `-wal`/`-shm`, parquet or protected app opened; no network call, order, RFQ, production edit, daemon action or git state change. Outcomes: graded legs dated Dec 26 or earlier. Dec 27–30: quotes, pool metadata, code and ESPN injury reports only.

## Files

| File | Rows | What it is |
|---|---:|---|
| `fill_prot_copies.jsonl` | 1,426 | `combo_fill` `*PROT` YES leg copies, ticker dates Dec ≤ 26: ask, bid (`side_bid // bid`), fill time, tip, label |
| `legs871.jsonl` | 215 | Unique legs with ask and bid, joined to CLA-808 `prot_unique_graded.json` (outcome `o`) and CLA-766 `prot_asof_legs.jsonl` (twin mids); integer-cent `ask_c`, `bid_c`, `pmid_c`, `pw_c`; `inplay` |
| `t1_anchor_cells.jsonl` | 15 | Hit − price, game-clustered t, Brier for ask / `*PROT` mid / mid − 1.5c / production p |
| `pool_legs_d2830.jsonl` | 28,618 | Flattened pool legs, builds Dec 28 12:08 → Dec 29 23:53 |
| `t3_pool_supply_d2830.json` | 3 | Per-slate `*PROT` YES supply by band, injury and model age at build |
| `inj_entries_d2630.jsonl` | 3,022 | ESPN NBA injury entries from the 27 snapshots Dec 26–30 (`ts`, entry id, name, team, status, ESPN `date`, comment) |
| `t4_missed_news_d29.json` | 1 | Dec 29 `*PROT` legs whose player had an Out/DTD update after the label fetch |
| `t5_sharp_feed_d2830.json` | 4 | Odds API `sharp_p` presence and poll age by game-line kind |
| `multiple_testing_ledger.jsonl` | 5 | Looks this pass (~30, all descriptive) |

## Programs (verbatim bodies; run one per call)

**Fill extract**
`grep '"combo_fill"' /workspace/master-betting/data/real_kalshi_combos.jsonl | jq -c '. as $r | (.legs // [])[] | ((.market_ticker // .ticker // "")) as $k | select(($k|split("-")[0]|test("PROT")) and ((.side//"yes")=="yes") and ($k|split("-")[1]|startswith("26DEC")) and ($k|split("-")[1][0:7] <= "26DEC26")) | {src:"fill", mt:$k, d:($k|split("-")[1][0:7]), g:($k|split("-")[1]), ts:($r.ts_pt // $r.ts // $r.placed_at), lab:($r.label // $r.tag), a:(.side_ask // .ask), b:(.side_bid // .bid), inj:.injury_status, ph:.phase, tip:.tip}' > S/fill_prot_copies.jsonl`

**Leg join**
`cat CLA-808_scripts/prot_unique_graded.json CLA-766_scripts/prot_asof_legs.jsonl S/fill_prot_copies.jsonl | jq -c -n 'def c(x): ((x*100)|round); def e16(s): (s|tostring|.[0:16]+":00Z"|fromdateiso8601); reduce inputs as $r ({O:{},T:{},F:{}}; if ($r|type)=="array" then reduce $r[] as $x (.; .O[$x.mt] = $x) elif ($r.src=="fill") then .F[$r.mt] += [$r] else .T[($r.l|split(":")[0])] = $r end) | . as $S | $S.F | to_entries[] | .key as $mt | [.value[] | select(.a != null and .b != null and .b > 0)] as $C | select(($C|length) > 0) | ($S.O[$mt]) as $o | select($o != null) | ($S.T[$mt]) as $t | ($C|map(c(.a))|add/length) as $ac | ($C|map(c(.b))|add/length) as $bc | {mt:$mt, d:$o.d, g:($mt|split("-")[1]), sp:$o.sp, ser:$o.ser, o:$o.o, ev:$o.ev, ncp:($C|length), ask_c:$ac, bid_c:$bc, pmid_c:(($ac+$bc)/2), pw_c:($ac-$bc), tw_asof_c:($t.am_c // null), tw_w_c:($t.aw_c // null), tw_last_c:($t.lm_c // null), inplay:([$C[]|select(.tip != null and .ts != null and ((e16(.tip)) < ((e16(.ts))+28800)))]|length > 0), inj:($C|map(.inj)|unique), labs:($C|map(.lab)|unique)}' > S/legs871.jsonl`

**Anchor cells** (scalar = non-hit; Cancelled dropped; t = mean residual / CR0 game-cluster SE)
`jq -s -c 'def sg(z): 1/(1+((0-z)|exp)); def lg(p): ((p|if .<0.01 then 0.01 elif .>0.99 then 0.99 else . end) as $q | ($q/(1-$q))|log); def rc(p): (if p >= 0.8 then 0.5*p + 0.5*sg(0.2253 + 0.8773*lg(p)) else p end); def cell($name; f): [ .[] | select(f) ] as $R | ($R|length) as $n | if $n==0 then {cell:$name,n:0} else ($R|map(.y)|add/$n) as $h | def gap(k): ($R|map(.y - .[k])|add/$n) as $m | ($R|group_by(.g)|map((map(.y - .[k] - $m)|add) as $s | $s*$s)|add) as $v | {gap_pp:(($m*1000|round)/10), t:(if $v>0 then (($m*$n/($v|sqrt))*100|round/100) else null end), brier:(($R|map((.y - .[k])*(.y - .[k]))|add/$n)*10000|round/10000), mean:(($R|map(.[k])|add/$n)*1000|round/10)}; {cell:$name, n:$n, games:($R|map(.g)|unique|length), hit:(($h*1000|round)/10), ask:gap("pa"), pmid:gap("pm"), fallback:gap("pf"), prodp:gap("pp")} end; [ .[] | select((.ev|test("Cancel"))|not) | . + {y:(if .o=="hit" then 1 else 0 end), pa:(.ask_c/100), pm:(.pmid_c/100), pf:((.pmid_c-1.5)/100)} | . + {pp:(if .sp=="nba" then rc(.pf) else .pf end)} | . + {prod:(.pa >= 0.87 and .pa <= 0.95 and .pw_c <= 4 and .pp >= 0.87 and (.inplay|not) and .sp=="nba"), g766:(.pa >= 0.96 and (.inplay|not))} ] | [ cell("all"; true), cell("pregame"; (.inplay|not)), ... (15 cells, see t1_anchor_cells.jsonl) ] | .[]' S/legs871.jsonl`

**Haircut walk-forward**
`jq -s -c '[ .[] | select(((.ev|test("Cancel"))|not) and (.inplay|not)) | . + {y:(if .o=="hit" then 1 else 0 end)} ] as $A | [0,0.5,1,1.5,2,2.5,3,3.5,4] | map(. as $h | {h:$h, tr:($A|map(select(.d=="26DEC23"))|(map((.y - (.pmid_c - $h)/100) as $r | $r*$r)|add/length*100000|round/100000)), te:($A|map(select(.d>"26DEC23"))|(map((.y - (.pmid_c - $h)/100) as $r | $r*$r)|add/length*100000|round/100000)), trgap:(...), tegap:(...)})' S/legs871.jsonl`

**Pool flatten**
`cat data/prewarm_pool/pool_2026122[89]*.json data/prewarm_pool/pool_202612[3]*.json | jq -c '. as $p | select(.generated_pt >= "2026-12-28T12") | (.legs // [])[] | ((.market_ticker // .ticker // "")) as $k | {gen:$p.generated_pt, mt:$k, prot:($k|split("-")[0]|test("PROT")), side, sp:.sport, kind, ask:.side_ask, bid:.side_bid, ifa:.injury_fetched_at, inj:.injury_status, mg:.model_generated, ph:.phase, st:.start_utc, ss:.start_source, tip:.game_tip_utc, shp:(.sharp_p != null), sha:.sharp_age_min, shs:.sharp_source, mp:.model_p, psp:.prob_stale_pregame}' > S/pool_legs_d2830.jsonl`

**Injury entries**
`cat data/raw/nba_v2/injuries/2026-12-2[6789]_T*.json data/raw/nba_v2/injuries/2026-12-30_T*.json | jq -c '.timestamp as $ts | .injuries[]? | .injuries[]? | {ts:$ts, eid:.id, fn:.athlete.firstName, ln:.athlete.lastName, tm:(.athlete.team.abbreviation // null), st:.status, dt:.date, sc:.shortComment}' > S/inj_entries_d2630.jsonl`

**Missed news (Dec 29)**: injury updates grouped by (entry id, date, status), keyed by `norm(first[0]+last)`; pool legs keyed by ticker segment 3 minus the 3-letter team and digits; `missed` = updates with `date > injury_fetched_at` and `date <= build`; `ondisk` = same with first snapshot ≤ build. Full body in the session log; output `t4_missed_news_d29.json`. The three matches were checked by hand against team and comment.

## Traps met

- jq precedence: `[.mt|split("-")[1][0:7], .ifa]` pipes `.mt` into both items; parenthesise each element.
- Fill `tip` has no seconds (`2026-12-24T00:30Z`) and `ts_pt` has a `-08:00` offset; parse both with `.[0:16]+":00Z"` and add 28,800 s to the PT one.
- Pool file name = build start; `generated_pt` = build finish (up to ~16 min later).
- Pool `injury_fetched_at` = model-run snapshot stamp, not a submit-time read.
