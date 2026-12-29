# CLA-680 scripts: follow-through on CLA-638 (live and sharp-market integration, by series, tight liquidity)

Claude Architect worker 4, Dec 28, 2026, from 07:03 AM PT. Research only.

- Every number in the report came from single-line inline `jq` programs over CLA-638's extracts. `cla680_live_sharp_gate_v2.py` is a Python port of the v2 gate. It **has not been executed**, because this runner asks for approval before running `python3`.
- No SQLite database, `-wal`/`-shm` file, parquet file or protected app was opened. No order or RFQ was created. No production file was edited.
- Holdout: the inputs only hold legs with a start on or before Dec 26, 2026. The in-game file covers Dec 9–14.

`S` = `/workspace/master-betting/research/claude_architect/reports/CLA-638_scripts`, `O` = `/workspace/master-betting/research/claude_architect/reports/CLA-680_scripts`.

## Files

| File | Rows | What it is |
|---|---:|---|
| `a1_move_hazard.json` | 1 | Consecutive tracker quote pairs, both tight, earlier ask 80–98c: share of pairs with a mid move of 2c+ (and 4c+), and the rate per hour, by sport × lead to start and by gap between quotes |
| `a2_halves_slope_daily.json` | 1 | Split-half (Dec 3–14 vs Dec 15–26) steam cells at a true 2c threshold; L3b cell by half; pass-through slope of `y − mid_T3h` on the move; daily under-reaction index |
| `a3_floor_requote_dabble.json` | 1 | Floor re-check replay at 0.85 and 0.90 (kept, dropped and added by the re-quote; ask-only admits); Dabble top-16 by T−3h mid vs by last mid, per date |
| `a4_tape_paired.json` | 1 | In-game tight sides, first observation per rung side per tape state; within-game stale-minus-fresh paired test |
| `shadow_v2_all.jsonl` | 32,368 | v2 backtest shadow rows (`cla680.live_sharp_gate.v2`) for every tracker leg, Dec 3–26 |
| `a5_v2_replay.json` | 1 | v1 vs v2 steam classes, v2 actions, floor flips, news-label rows, Dec 26 by action |
| `a6_moved_haircut_wf.json` | 1 | Walk-forward of a "moved either way" haircut on tight legs (S680-1) |
| `cla680_live_sharp_gate_v2.py` | | Unexecuted Python port of the v2 gate and of the backtest stage |

## Programs (run in this order)

a1 (move hazard):

```
jq -s -c 'map(select(.tip != null and .t != null) | . + {m: (if (.b != null and .b > 0) then ((.a + .b)/2) else .a end), w: (if (.b != null and .b > 0) then (((.a - .b)*100)|round) else 99 end), tp: ((.tip + "Z")|fromdateiso8601), ts: ((.t + "Z")|fromdateiso8601)}) | group_by(.l) | map(sort_by(.ts) | . as $q | [range(1; length) as $i | $q[$i-1] as $p | $q[$i] as $c | {sp: $c.sp, dt: (($c.ts - $p.ts)/60), ld: (($c.tp - $p.ts)/60), band: ($p.a >= 0.80 and 0.98 >= $p.a), tight: (5 > $p.w and 5 > $c.w), dm: (($c.m - $p.m)*100)}]) | flatten | map(select(.band and .tight and .dt > 1)) | def hz: length as $n | (map(.dt)|add/60) as $h | (map(select((.dm|fabs) >= 1.95))|length) as $m2 | (map(select((.dm|fabs) >= 3.95))|length) as $m4 | {pairs: $n, hours: ($h*10|round/10), med_dt: (map(.dt)|sort|.[($n/2|floor)]|round), mv2: $m2, mv4: $m4, p_mv2_pair: ($m2/$n*1000|round/10), haz2_per_h: ($m2/$h*1000|round/1000), haz4_per_h: ($m4/$h*1000|round/1000), dn2: (map(select(-1.95 >= .dm))|length), up2: (map(select(.dm >= 1.95))|length)}; {by_sport_lead: (group_by([.sp, (if .ld > 360 then "a_gt6h" elif .ld > 180 then "b_3to6h" elif .ld > 60 then "c_1to3h" else "d_lt1h" end)]) | map({k: (.[0].sp + "|" + (if .[0].ld > 360 then "a_gt6h" elif .[0].ld > 180 then "b_3to6h" elif .[0].ld > 60 then "c_1to3h" else "d_lt1h" end))} + hz)), by_gap: (group_by(if .dt > 120 then "d_gt120" elif .dt > 60 then "c_60to120" elif .dt > 30 then "b_30to60" else "a_le30" end) | map({k: (if .[0].dt > 120 then "d_gt120" elif .[0].dt > 60 then "c_60to120" elif .[0].dt > 30 then "b_30to60" else "a_le30" end)} + hz)), all: hz}' S/q_slim.jsonl > O/a1_move_hazard.json
```

a2 (split halves, slope, daily index). `st` is CLA-638's statistic helper; `ols` is the slope of `r = y − mid_T3h` on `x = (mid − mid_T3h)`, with game-clustered SE:

```
jq -s -c 'def st(f): …(as CLA-638)…; def ols: length as $n | (map(.x)|add/$n) as $mx | (map(.r)|add/$n) as $mr | (map((.x-$mx)*(.x-$mx))|add) as $sxx | ((map((.x-$mx)*(.r-$mr))|add)/$sxx) as $b | ($mr - $b*$mx) as $al | ((group_by(.g)|map(map((.x-$mx)*(.r - $al - $b*.x))|add)|map(.*.)|add)|sqrt/$sxx) as $se | {n: $n, beta: …, se: …, t_vs1: (($b-1)/$se), t_vs0: ($b/$se)}; map(select(in band and .midE != null) | . + {wc: T/W, s: ((.mid - .midE)*100), h: (if "2026-12-15" > .d then "H1" else "H2" end), arr: (.qcE not in band)} | . + {mv: (if .s >= 1.95 then "UP2" elif -1.95 >= .s then "DN2" else "FLAT" end), x: (.s/100), r: (.y - .midE)}) as $A | {halves: ($A|group_by([.h,.wc,.mv])|… st(.mid), st(.midE)), l3b: (wide and (UP2 or arrived wide)) by half, l3b_dec26, slope: ($A|group_by([.wc,.h])|… ols), slope_sport_tight, daily: (tight moved legs by date: R = mean((y − mid)·sign(s)), RE = mean((y − midE)·sign(s))), float_edge, half_cent_15}' S/j638.jsonl > O/a2_halves_slope_daily.json
```

Daily autocorrelation (lag 1 over the 20 dates with moved tight legs) and the 1.5c rounding check:

```
jq -c '.daily as $D | ($D|length) as $n | [range(1; $n) | {a: $D[.-1].R, b: $D[.].R}] as $P | … {pairs, lag1_corr, mean_R_w, sd_R, sign_follow}' O/a2_halves_slope_daily.json
jq -s -c 'map(select(.midE != null and in band) | ((.mid - .midE)*100) as $s | select(0.01 > (($s|fabs) - 1.5|fabs)) | {r: ($s|round), raw: ($s|fabs > 1.5)}) | group_by([.r, .raw]) | map({round_to: .[0].r, above_15: .[0].raw, n: length})' S/j638.jsonl
```

a3 (floor replay and Dabble). `pick(f)` sorts by `f` descending and fills 16 legs greedily with at most 2 legs per game and 1 per player entity (`ent`):

```
jq -s -c 'def st(f): …; def pick(f): sort_by(0 - f) | reduce .[] as $r ({o: [], gc: {}, ec: {}}; if (.o|length) >= 16 or ((.gc[$r.g] // 0) >= 2) or ((.ec[$r.ent // $r.l] // 0) >= 1) then . else .o += [$r] | .gc[$r.g] = ((.gc[$r.g] // 0) + 1) | .ec[$r.ent // $r.l] = 1 end) | .o; map(select(.midE != null and .a != null and 0.98 >= .a and in band)) as $A | {floors: ([0.85, 0.90] | map(. as $F | {F, keep: (midE ≥ F and mid ≥ F), drop_by_requote: (midE ≥ F > mid), add_by_requote: (F > midE and mid ≥ F), ask_only_fresh: (F > mid and ask ≥ F), same two for NBA+NHL only})), dabble: (NBA+NHL, tight at both quotes, both mids ≥ 0.80, by date: pick(.midE) vs pick(.mid); hits, expected hits at the last mid, overlap; days with 16 legs on both)}' S/j638.jsonl > O/a3_floor_requote_dabble.json
```

a4 (in-game tape, paired within game):

```
jq -s -c 'map(select(.qc == "TIGHT") | . + {ts: (if .mm then "mismatch" elif .age > 120 then "stale120" else "fresh" end)}) | (group_by(.tk + ":" + .s + ":" + .ts) | map(sort_by(.t)|first)) as $F | {first_obs: ($F|group_by(.ts)|…), paired_games: ($F|group_by(.g)| per game mean(y − mid) on fresh f and on non-fresh s | keep games with both | d = s − f | {games, mean_diff_pts, sd, t, neg_games}), by_league_first: …}' S/live_sides.jsonl > O/a4_tape_paired.json
```

v2 shadow rows (exact program; reference two-sided means `aE − midE > 0.0001` and implied `bE = 2·midE − aE ≥ 0.30`; steam in integer half-cents):

```
jq -c 'def band: (. == "TIGHT" or . == "WIDE_5_7" or . == "WIDE_BB"); (if .midE == null then null else (2*.midE - .aE) end) as $bE | ((.midE != null) and ((.aE - .midE) > 0.0001) and ($bE >= 0.2999)) as $refok | (if $refok then (((.mid*200)|round) - ((.midE*200)|round)) else null end) as $s2 | (if $s2 == null then "NOT_EVALUATED" elif $s2 >= 4 then "UP2" elif -4 >= $s2 then "DN2" else "FLAT" end) as $sc | (if .midE == null then null elif (((.mid - .midE)*100)|round) > 1 then "UP2" elif -1 > (((.mid - .midE)*100)|round) then "DN2" else "FLAT" end) as $v1 | ([ (if (.qc|band|not) then "L0_QUOTE_CLASS" else empty end), (if .sp == "ncaab" then "L0_NCAAB_LIVE_EXCLUDED" else empty end), (if $sc == "NOT_EVALUATED" then "L2_STEAM_NOT_EVALUATED" else empty end), (if ($sc == "UP2" or $sc == "DN2") then "L2_STEAM_RECHECK_FLOOR" else empty end), (if ($refok and .midE >= 0.85 and 0.85 > .mid) then "L2_FLOOR_FLIP_DOWN" else empty end), (if (.qc == "WIDE_5_7" or .qc == "WIDE_BB") then "L3_WIDE_PRICE_AT_MID" else empty end), (if (.injF != .injL) then "L4_NEWS_CHANGED_REQUOTE" else empty end)]) as $fl | {schema: "cla680.live_sharp_gate.v2", rule_version: "cla680-v2-backtest", slate_date: .d, leg: .l, series: .se, side: .sd, sport: .sp, game: .g, ask: .a, bid: .b, mid: ((.mid*10000|round)/10000), width_c: .w, quote_class: .qc, quote_lead_min: .ld, mid_ref: (if .midE == null then null else ((.midE*10000|round)/10000) end), ref_class: .qcE, ref_two_sided: $refok, steam_halfc: $s2, steam_class: $sc, steam_class_v1: $v1, floor: 0.85, flags: $fl, p_use: (if (.qc|band) then ((.mid*10000|round)/10000) else null end), action: (if (.qc|band|not) or .sp == "ncaab" then "BLOCK" elif 0.85 > .mid then "BLOCK_FLOOR" elif (.qc == "WIDE_5_7" or .qc == "WIDE_BB") then "PRICE_AT_MID" else "PASS" end), y: .y}' S/j638.jsonl > O/shadow_v2_all.jsonl
```

a5 groups `shadow_v2_all.jsonl` by `[steam_class_v1, steam_class]`, by `action`, by steam class (tight only, scored at `mid` and at `mid_ref`), by `L2_FLOOR_FLIP_DOWN`, by the news-label flag and by Dec 26 action (statistics clustered on `game`).

a6 (walk-forward of the moved-either-way haircut; tight, steam evaluated; test dates from the sixth date):

```
jq -s -c 'map(select(.quote_class == "TIGHT" and (.steam_class == "UP2" or .steam_class == "DN2" or .steam_class == "FLAT"))) as $A | ($A|map(.slate_date)|unique) as $D | [range(5; $D|length) as $i | $D[$i] as $d | ($A|map(select($d > .slate_date and .steam_class != "FLAT"))) as $P | (if ($P|length) > 0 then (($P|map(.y - .mid)|add)/(($P|length) + 200)) else 0 end) as $off | $A|map(select(.slate_date == $d and .steam_class != "FLAT"))|map(([[(.mid + $off), 0.99]|min, 0.01]|max) as $p | {d: $d, sp: .sport, off: $off, df: (((.y - $p)*(.y - $p)) - ((.y - .mid)*(.y - .mid))), r: (.y - .mid)})] | flatten as $T | … {test_legs, test_dates, mean_df, t_date (date-clustered), final_off, test_resid, by_sport, dates_neg_resid}' O/shadow_v2_all.jsonl > O/a6_moved_haircut_wf.json
```

Efficiency (hit ÷ ask, NBA+NHL tight, by v2 steam class): `jq -s -c 'map(select(.quote_class == "TIGHT" and .sport != "ncaab")) | group_by(.steam_class) | map(… eff: hit/ask, eff10: pow(hit/ask; 10))' O/shadow_v2_all.jsonl`.

## Traps met

- **Float rounding on half-cent mids.** `((mid − midE)*100)|round` on a nominal 1.5c move returns 1 or 2 by floating-point noise (263 → ±1, 1,098 → ±2). Compare integer half-cents: `(mid*200)|round`.
- **One-sided references.** A T−3h quote with no bid has `midE == aE`; v1 treated it as a mid. Check `aE − midE > 0` and the implied bid.
- The tracker has no in-game prop rows, no `*PROT` rows, no NFL/NCAAF/MLB rows and no book stamps, so v2 rules L0 start-source, L2b, L4 fail-closed and L5 can only be exercised in live shadow use.
