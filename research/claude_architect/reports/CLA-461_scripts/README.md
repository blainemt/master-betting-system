# CLA-461 scripts — source-status post-mortem (research only)

Run from `/workspace/master-betting`. All programs are single-line inline `jq` (Python, `jq -f` refused in the parallel runner). No SQLite database opened. No settlement for games dated 2026-12-27 or later is used: P0 drops any combo with a leg whose ticker date token is >= 26DEC27 (32 of 604 combos).

## Files

| file | rows | made by |
|---|---|---|
| `combos.jsonl` | 572 tickets | P0 |
| `money_rows.jsonl` | fill / settlement events | P1a |
| `tickets.jsonl` | 572 | P1b |
| `tl.jsonl` | 18,336 ticket-legs | P2 |
| `tl2.jsonl` | 18,336 (+ asof, tip, mtt_r, player_key) | P3 |
| `nba_in.jsonl`, `nba_avail.jsonl` | 6,638 NBA player ticket-legs (+ ESPN tier at placement) | P4 (CLA-300 stage L2 body, unchanged) |
| `tl3.jsonl` | 18,336 (+ tp tier, ph phase, vk void kind) | P5 |
| `p1_rule_replay.json` | two-sided ticket replay, 15 rules | P6 |
| `p2_unique_leg_cells.jsonl` | unique-leg calibration cells | P7 |
| `p3_miss_attribution.json` | flag share of legs vs misses | P8 |
| `p4_ticket_status.json` | void / after-start ticket detail, winners | P9 |
| `p5_ticket_roi_by_phase.json` | ROI and expected wins by phase mix | P10 |
| `p6_walkforward_brier.json` | fit Dec 1-15, test Dec 16-26 | P11 |
| `p7_phase_detail.json` | width x phase, tipping by slate, after-start by sport | P12 |
| `rc26.jsonl` | 26 Dec 26 audit receipts, slim | P13 |

## Key definitions

- `ph`: v4 `phase` if known, else from `mtt_r = (tip_utc - asof_utc)/60`: >0 pre; (-15,0] tipping; <=-15 live; null unknown.
- `tp`: ESPN tier at the ticket as-of from the latest snapshot at or before it; `OLD` if that snapshot is >180 min old; `Q_FRESH` if Questionable with note <24 h.
- `vk`: void kind from `expiration_value` text: "protected" -> PROT_EXIT; "Sleeper" -> LEFT_Q2; else DNP.
- B452: `(prot and side==yes and ask<0.96) or sport==ncaab`.
- Game cluster `g` = second ticker segment.

## Programs

P0 (combos, sealed filter, UUIDv7 placement ms):
```
grep '"leg_grades"' data/real_kalshi_combos.jsonl | jq -s -c 'def mo: {"JAN":"01","FEB":"02","MAR":"03","APR":"04","MAY":"05","JUN":"06","JUL":"07","AUG":"08","SEP":"09","OCT":"10","NOV":"11","DEC":"12"}; def gd: (split("-")[1] // "") as $s | if ($s|test("^[0-9]{2}[A-Z]{3}[0-9]{2}")) then "20" + $s[0:2] + "-" + (mo[$s[2:5]] // "00") + "-" + $s[5:7] else null end; def hx: ascii_downcase | explode | reduce .[] as $c (0; . * 16 + (if $c >= 97 then $c - 87 else $c - 48 end)); group_by(.ticker) | map(sort_by(.graded_at) | last) | map(. as $r | ($r.legs | map(.market_ticker | gd)) as $ds | select(($ds | map(select(. == null or . >= "2026-12-27")) | length) == 0) | {tk: ($r.ticker | split("-")[1]), combo: $r.ticker, tag: $r.tag, stake: $r.stake, pnl: $r.pnl, tr: $r.ticket_result, n: ($r.legs|length), nv: $r.n_void, nm: $r.n_miss, oid_ms: (($r.order_id // "") | split(",")[0] | if length >= 12 then (.[0:8] + .[9:13] | hx) else null end), maxgd: ($ds|max), legs: ($r.legs | map({mt: .market_ticker, sd: .side, o: .outcome, a: .side_ask, sp: (.sport_from_series // .sport), gd: (.market_ticker|gd), ser: .series, ev: .expiration_value}))}) | .[]' > research/claude_architect/reports/CLA-461_scripts/combos.jsonl
```

P1a / P1b (money rows, then tickets):
```
grep -v '"leg_grades"' data/real_kalshi_combos.jsonl | jq -c 'select(.event=="combo_fill" or .event=="accept_fill" or .event=="accept_fill_reconstructed" or .event=="missed_legs_final_regrade" or .event=="combo_placed" or .event=="settlement" or .event=="close") | {s:1, ticker, e:.event, stake:(.stake // .stake_allin // .cost), rev:(.revenue // .payout), won, ts:.ts_pt, st:.settled_time}' > research/claude_architect/reports/CLA-461_scripts/money_rows.jsonl
cat research/claude_architect/reports/CLA-461_scripts/money_rows.jsonl research/claude_architect/reports/CLA-461_scripts/combos.jsonl | jq -c -n 'reduce inputs as $r ({m:{},out:[]}; if $r.s==1 then .m[$r.ticker] += [$r] else .out += [$r + {money: (.m[$r.combo] // [])}] end) | .out[] | . as $c | {tk, combo, tag, tr, n, nv, nm, oid_ms, maxgd, legs, stake: ([$c.money[] | select(.e != "settlement" and .e != "close") | .stake | select(. != null)] | first), stake_src: ([$c.money[] | select(.e != "settlement" and .e != "close" and .stake != null) | .e] | first), rev: ([$c.money[] | select(.e=="settlement" or .e=="close") | .rev | select(. != null)] | first), ts_pt: ([$c.money[] | .ts | select(. != null)] | first)}' > research/claude_architect/reports/CLA-461_scripts/tickets.jsonl
```

P2 (join v4 status):
```
cat research/claude_architect/reports/CLA-300_scripts/shadow_placed_ticket_legs_v4.jsonl research/claude_architect/reports/CLA-461_scripts/tickets.jsonl | jq -c -n 'reduce inputs as $r ({v:{},st:{},out:[]}; if $r.schema then .v[$r.ticket + "|" + $r.leg] = $r | .st[$r.ticket] = $r.placed_stake_usd else .out += [$r] end) | . as $S | .out[] | . as $t | .legs[] | . as $l | ($S.v[$t.tk + "|" + $l.mt + ":" + $l.sd]) as $v | {tk:$t.tk, tag:$t.tag, tr:$t.tr, n:$t.n, nv:$t.nv, nm:$t.nm, oid_ms:$t.oid_ms, stake:($t.stake // $S.st[$t.tk]), rev:$t.rev, gd:$l.gd, sp:({"cbb":"ncaab","cfb":"ncaaf"}[$l.sp] // $l.sp), mt:$l.mt, ser:$l.ser, sd:$l.sd, o:$l.o, ev:$l.ev, a:($l.a // $v.ask_paid), inv4:($v != null), cls:$v.cls, prot:($l.mt|split("-")[0]|test("PROT")), phase:$v.phase, mtt:$v.min_to_tip, chg:$v.quote_change_age_min, look:$v.look_age_min, w:$v.width, pref:$v.p_ref, tier:$v.avail_tier, cell:$v.void_cell, snapage:$v.avail_snap_age_min, status:$v.status, flags:$v.flags, inj:$v.inj_label, model_age:$v.model_age_h, pm:$v.p_model}' > research/claude_architect/reports/CLA-461_scripts/tl.jsonl
```

P3 (as-of, tip, player key):
```
cat research/claude_architect/reports/CLA-300_scripts/shadow_placed_ticket_legs_v4.jsonl research/claude_architect/reports/CLA-461_scripts/tl.jsonl | jq -c -n 'reduce inputs as $r ({A:{},T:{},out:[]}; if $r.schema then .A[$r.ticket] = $r.asof_utc | (if $r.tip_utc != null then .T[$r.ticker|split("-")[1]] = $r.tip_utc else . end) else .out += [$r] end) | . as $S | .out[] | (.mt|split("-")) as $p | ($S.A[.tk]) as $as | ($S.T[$p[1]]) as $tip | . + {asof_utc:$as, tip_utc:$tip, g:$p[1], mtt_r:(if $as != null and $tip != null then ((($tip|fromdateiso8601) - ($as|fromdateiso8601))/60|round) else null end), gl:($p[0]|test("GAME|SPREAD|TOTAL|WINMARGIN|1H|1Q|ML|TEAMTOTAL")), player_key:(if ($p[0]|test("GAME|SPREAD|TOTAL|WINMARGIN|1H|1Q|ML")) or ($p|length) < 3 then null else (.sp + "-" + $p[2]) end)}' > research/claude_architect/reports/CLA-461_scripts/tl2.jsonl
```

P4: `jq -c 'select(.sp=="nba" and .asof_utc != null and .player_key != null) | . + {sport:.sp}' tl2.jsonl > nba_in.jsonl`, then `cat CLA-300_scripts/espn_labels.jsonl nba_in.jsonl | jq -c -n '<body of CLA-300_scripts/stage_l2_asof_avail.jq>' > nba_avail.jsonl` (body unchanged).

P5 (merge tier, phase, void kind):
```
cat research/claude_architect/reports/CLA-461_scripts/nba_avail.jsonl research/claude_architect/reports/CLA-461_scripts/tl2.jsonl | jq -c -n 'reduce inputs as $r ({M:{},out:[],seen:{}}; if $r.avail != null or ($r|has("avail")) then (if .seen[$r.tk+$r.mt+$r.sd] then . else .M[$r.tk + "|" + $r.mt + "|" + $r.sd] = $r.avail | .seen[$r.tk+$r.mt+$r.sd] = true end) else .out += [$r] end) | . as $S | .out[] | ($S.M[.tk + "|" + .mt + "|" + .sd]) as $av | . + {tp:(if $av == null then null elif $av.tier == null then "NO_SNAP" elif $av.snap_age_min > 180 then "OLD" elif $av.tier == "QUESTIONABLE" then (if $av.fresh then "Q_FRESH" else "Q_OLD" end) else $av.tier end), ph:(if .phase != null and .phase != "unknown" then .phase elif .mtt_r == null then "unknown" elif .mtt_r > 0 then "pre" elif .mtt_r > -15 then "tipping" else "live" end), vk:(if .o != "void" then null elif (.ev//"")|test("protected";"i") then "PROT_EXIT" elif (.ev//"")|test("Sleeper";"i") then "LEFT_Q2" else "DNP" end)}' > research/claude_architect/reports/CLA-461_scripts/tl3.jsonl
```

P6 (ticket replay) uses `def fl($k)` with the 15 rule keys shown in the report §5 and:
`map(select(.asof_utc != null and .gd >= "2026-12-01")) | group_by(.tk) | map({tk, d, won:(tr in yes/scalar), nm, stake, legs}) as $T | rules | map(. as $k | ($T | map(. as $t | ($t.legs|map(select(fl($k)))) as $F | {won, nm, nf, fm, fmb:(misses flagged by rule or B452), nb:(B452 misses)})) as $R | {... lost_rescued: (not won and nm>0 and fm==nm), won_touched: (won and nf>0), rescued_after_452: (fmb==nm and nb<nm)})`. The exact one-line body is the command recorded in the session; rebuild it from this skeleton (field names match `p1_rule_replay.json`).

P7 (unique-leg cells): unique by `mt+sd`, stat helper `st` = n, games, hit, ask, Δ = mean(y − ask), SE = sqrt(Σ_g R_g²)/n, z, Brier at ask; computed for all / early (gd <= 12-15) / late / net of B452 / net-late.

P8-P13: as described in the report sections 9, 5, 5, 7, 7, 8; each is a `jq -s -c` group-by over `tl3.jsonl` (P13 reads `cat research/preflight/receipts/2026-12-26/*.json | jq -c '{rc:1, rid:.ticket_id, at:.audited_at_utc, verdict, blocks, legs:[.legs[]|{t:.ticker, sd:.side, ck:.checks, sb:.scoreboard.state, st:.start_utc}]}'`).

## Traps met

1. CLA-300's v4 placed table (and `placed_nba_avail.jsonl`) hold no void legs; voids come only from `leg_grades`.
2. `stage_l2_asof_avail.jq` reads `.sport`, not `.sp`; feed it `sport` or it fails with "Cannot index object with null".
3. pgx join key keeps the jersey digits (`26DEC03CLECHI-CHIBHIELD8`).
4. jq precedence: `.o=="miss" and b452|not` negates the whole conjunction; write `(b452|not)`. `map(... ) as $F` outside the map leaves `$t` unbound.
5. `combo_grades.jsonl` (CLA-300) has 737 rows because it is not deduplicated by combo ticker; 604 unique combos exist on disk, 572 before Dec 27.
6. Most "rescues" by phase/coverage rules are whole-ticket abstentions; check `rescue_is_abstention` before reading a rescue count.
