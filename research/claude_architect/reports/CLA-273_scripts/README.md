# CLA-273 scripts and reproduction

Recipe audit engine: the executed form of the audit CLA-183 specified (anchor probability, `joint_ratio`, sharpening guard) plus a sixteen-leg set selector.

Everything here ran as single-line `jq` pasted inline on 2026-12-27 between 09:14 and 09:55 PT. Python was refused (`python3 -c "print(1)"` returned "requires approval"), so **`recipe_audit_engine.py` and `test_recipe_audit_engine.py` have never been executed**. `jq -f` is refused too: to run a stage, paste the body of its `.jq` file between single quotes. No SQLite file was opened.

`S` = `research/claude_architect/reports/CLA-273_scripts`, `R` = `research/claude_architect/reports`. Type both in full; shell variables are refused. Use absolute paths with output redirects (`cd … && … > file` is refused).

## Files

| File | Rows | What it is |
|---|---:|---|
| `stage_a_leg_audit.jq` | | Stage A. `jq -c '<body>' raw_legs.jsonl` → `cla273.recipe_audit.leg.v1` |
| `stage_b_ticket_audit.jq` | | Stage B. `jq -s -c '<body>' ticket_legs.jsonl` → `cla273.recipe_audit.ticket.v1` |
| `stage_c_sixteen_set.jq` | | Stage C. `cat cfgs.jsonl legs.jsonl \| jq -s -c '<body>'` → `cla273.sixteen_set.v1`, one row per cfg |
| `recipe_audit_engine.py`, `test_recipe_audit_engine.py` | | Python port and 21 tests. Not executed |
| `tests/fx_legs_in.jsonl` → `fx_legs_golden.jsonl` | 18 | Stage A fixtures and goldens |
| `tests/fx_tickets_in.jsonl` → `fx_tickets_golden.jsonl` | 85 → 13 | Stage B fixtures and goldens |
| `tests/fx_set_in.jsonl` → `fx_set_legs.jsonl`; `fx_set_cfgs.jsonl` → `fx_set_golden.jsonl` | 120; 4 | Stage C fixtures and goldens |
| `tests/cfg_kalshi.json` | 1 | Leftover single cfg from the first stage C draft; unused |
| `in_trk_2026-12-27.jsonl` | 1,310 | Last pregame tracker quote per leg, Dec 27 slots to 09:00 |
| `shadow_legs_2026-12-27.jsonl` | 1,310 | Stage A on the above |
| `cfg_2026-12-27.jsonl`, `shadow_set16_2026-12-27.jsonl` | 2 | Stage C configs (`kalshi`, `dabble_style`) and sets |
| `shadow_set16_ticket_legs_2026-12-27.jsonl`, `shadow_tickets_2026-12-27.jsonl` | 32, 2 | The sets as $10 tickets through stage B |
| `in_ledger_legs.jsonl`, `replay_ticket_legs.jsonl`, `replay_tickets.jsonl` | 6,382; 6,382; 175 | Real placed tickets Dec 1–25 through stages A and B |
| `in_dec26_legs.jsonl`, `replay_legs_2026-12-26.jsonl`, `cfg_2026-12-26.jsonl`, `replay_set16_2026-12-26.jsonl` | 1,265; 1,265; 2; 2 | Dec 26 forward slate through stages A and C |
| `sets.jsonl` | 2,652 | Disjoint one-per-game sets from the tracked panel: `d, rk` (ranker `c` or `m`), `N`, `layer`, `chunk`, `jc`, `jm`, `ja`, `n_over`, `n97u`, `hits`, `win`, `n_ncaab`, `minm`, `minc` |

## Adapters (raw source → stage A input)

Tracker, today (one row per leg, last quote before start):

```
grep -h -F '"slot":"2026-12-27T' research/forward_tracker/log.jsonl | jq -s -c 'map({leg, ticker, side, sport, market, player, team, thr: .threshold, game: .game_id, tip, lt: .logged_at, slot, ask, bid, cal_p, model_p, inj: .injury}) | group_by(.leg) | map(map(select(.lt < .tip)) | select(length > 0) | max_by(.lt)) | .[]' > S/in_trk_2026-12-27.jsonl
```

Placed-ticket ledger (covered legs only; `ask_only` makes the anchor ask − 1c):

```
jq -c 'select(.ask != null and .cal_p != null and (.result == "hit" or .result == "miss") and .ask > 0.02 and .ask < 1 and .cal_p > 0 and .cal_p < 1) | {leg: (.ticker + ":" + .side), ticker, side, sport, market: (if .player != null then ("player_" + (.stat // "prop")) else (.market // null) end), player, thr, game: .event_id, slate: .slate_date, tip: null, lt: .placed, ask, bid: null, cal_p, ask_only: true, ticket_id: .combo, stake_usd: null, posted_multiplier: null, result: (if .result == "hit" then 1 else 0 end)}' research/loss_autopsy/legs_all.jsonl > S/in_ledger_legs.jsonl
```

Dec 26 panel:

```
jq -c 'select(.a != null and .b != null and .c != null and .lt < .tip) | (.l | split(":")[0]) as $tk | ($tk | split("-")) as $seg | {leg: .l, ticker: $tk, side: .sd, sport: .sp, market: ("player_" + ($seg[0] | ascii_downcase)), player: $seg[2], thr: ($seg[3] // null), game: .g, slate: .d, tip: .tip, lt: .lt, ask: .a, bid: .b, cal_p: .c, is_player_prop: true, result: .y}' R/CLA-174_scripts/panel_dec26.jsonl > S/in_dec26_legs.jsonl
```

Set → ticket legs (routed YES props become the protected leg, anchored on the standard twin's mid):

```
cat S/shadow_set16_2026-12-27.jsonl S/shadow_legs_2026-12-27.jsonl | jq -s -c '(map(select(.schema == "cla273.sixteen_set.v1"))) as $sets | map(select(.schema == "cla273.recipe_audit.leg.v1")) as $rows | $sets[] as $s | ($s.legs | map(.leg)) as $ids | $rows[] | select(. as $r | any($ids[]; . == $r.leg)) | . + {ticket_id: ("SET16|" + $s.slate + "|" + $s.cfg_id), venue: $s.venue, stake_usd: 10} | if (.prot_route == "ROUTE_PROT_TWIN" and $s.venue == "kalshi") then . + {ticker: .kalshi_ticker, series: (.series + "PROT"), is_prot: true, prot_route: "IS_PROT", anchor_src: "twin_mid", p_leg_src: "twin_mid"} else . end' > S/shadow_set16_ticket_legs_2026-12-27.jsonl
```

Stage C configs are plain rows, for example `{"cfg":true,"cfg_id":"kalshi","venue":"kalshi","n":16,"capped":[],"slate":"2026-12-27"}`. Optional keys: `pool_venue` (take legs quoted on another venue), `games` (restrict the pool), `capped` (tickers at their exposure cap).

## Analysis programs

P1. Disjoint one-per-game sets (writes `sets.jsonl`):

```
jq -s -c 'def joint(f): (map(f|log)|add|exp); def mk($R; f; $N; $rk): ($R | group_by(.d) | map(. as $day | ($day | group_by(.g) | map(sort_by(0 - f))) as $G | ([$G[]|length]|max) as $J | [range(0; $J) as $j | ($G | map(select(length > $j) | .[$j]) | sort_by(0 - f)) as $L | range(0; (($L|length) / $N | floor)) as $k | $L[($k*$N):(($k+1)*$N)] | {d: .[0].d, rk: $rk, N: $N, layer: ($j+1), chunk: ($k+1), jc: joint(.c), jm: joint(.m), ja: joint(.a), n_over: (map(select((.c - .m) > 0.05))|length), n97u: (map(select(.c >= 0.97 and .m < 0.97))|length), hits: (map(.y)|add), win: (if (map(.y)|add) == $N then 1 else 0 end), n_ncaab: (map(select(.sp == "ncaab"))|length), minm: (map(.m)|min), minc: (map(.c)|min)}]) | add); (map(select(.post == 0 and .c != null and .m != null and .a != null and .a < 1 and .m < 1 and .c < 1 and .m > 0 and ((.a - .m) * 2) <= 0.051 and (.c >= 0.90 or .m >= 0.90)))) as $R | (mk($R; .c; 16; "c") + mk($R; .m; 16; "m") + mk($R; .c; 8; "c") + mk($R; .m; 8; "m")) | .[]' R/CLA-116_scripts/panel_trk.jsonl > S/sets.jsonl
```

P2. Set scores by ratio band and A1 (report 6.3). Columns: key, group, sets, dates, perfect, rate, mean `jm`, mean `jc`, rate − `jm`, SE, Brier `jm`, Brier `jc`, Brier `jc` − `jm`, SE:

```
jq -s -r 'def r4: (.*10000|round/10000); def stt: length as $n | (map(.win - .jm)|add/$n) as $r | (group_by(.d)|map({e: (map(.win - .jm - $r)|add), s: (map(((.jc - .win)*(.jc - .win)) - ((.jm - .win)*(.jm - .win)))|add), n: length})) as $c | ($c|length) as $D | (($c|map(.s)|add)/$n) as $dm | [$n, $D, (map(.win)|add), (map(.win)|add/$n|r4), (map(.jm)|add/$n|r4), (map(.jc)|add/$n|r4), ($r|r4), (if $D>1 then (((($D/($D-1))*($c|map(.e*.e)|add))|sqrt)/$n|r4) else null end), (map((.jm - .win)*(.jm - .win))|add/$n|r4), (map((.jc - .win)*(.jc - .win))|add/$n|r4), ($dm|r4), (if $D>1 then (((($D/($D-1))*($c|map((.s - $dm*.n)*(.s - $dm*.n))|add))|sqrt)/$n|r4) else null end)]; map(. + {ratio: (.jc/.jm)}) | map(. + {rb: (if .ratio < 0.9 then "a_lt0.9" elif .ratio < 1.1 then "b_0.9_1.1" elif .ratio < 1.5 then "c_1.1_1.5" elif .ratio < 2.5 then "d_1.5_2.5" else "e_ge2.5" end), a1: (if (.ratio > 1.5 or .n_over >= 4) then "A1_flag" else "A1_clear" end)}) | (group_by(.rk + "|" + (.N|tostring)) | map(. as $g | ($g[0].rk + "|" + ($g[0].N|tostring)) as $k | ([[$k, "ALL"] + ($g|stt)] + ($g | group_by(.rb) | map([$k, .[0].rb] + stt)) + ($g | group_by(.a1) | map([$k, .[0].a1] + stt)))) | add) | .[] | @tsv' S/sets.jsonl
```

P3. Walk-forward weight on the model's joint claim (report 6.3):

```
jq -s -c 'def r4: (.*10000|round/10000); def cl: if . > 0.999 then 0.999 elif . < 0.001 then 0.001 else . end; def P($b): (((.jm|log)*(1 - $b)) + ((.jc|log)*$b)) | exp | cl; def ll($b): (P($b)) as $p | if .win == 1 then (0 - ($p|log)) else (0 - ((1 - $p)|log)) end; def best($tr): [range(0; 21)] | map((. - 5) / 10) | map(. as $b | {b: $b, l: ($tr | map(ll($b)) | add)}) | min_by(.l) | .b; def sq: . * .; group_by(.rk + "|" + (.N|tostring)) | map(. as $g | ($g|map(.d)|unique) as $dates | [$dates[5:][] as $d | ($g|map(select(.d < $d))) as $tr | best($tr) as $b | $g[] | select(.d == $d) | . + {b: $b, pb: P($b)}] | {k: (.[0].rk + "|" + (.[0].N|tostring)), n: length, dates: (map(.d)|unique|length), wins: (map(.win)|add), bs: (group_by(.d)|map(.[0].b)), brier_jm: (map((.jm - .win)|sq)|add/length|r4), brier_jc: (map((.jc - .win)|sq)|add/length|r4), brier_wf: (map((.pb - .win)|sq)|add/length|r4)}) | .[]' S/sets.jsonl
```

P4. Leg flags on the tracked panel (report 6.1). Columns: key, legs, dates, hit, mean mid, hit − mid, SE, mean model, hit − model, SE:

```
jq -s -r 'def r4: (.*10000|round/10000); def st(f): length as $n | (map(.y - f)|add/$n) as $r | (group_by(.d) | map({e: (map(.y - f - $r)|add)})) as $c | ($c|length) as $D | [$n, $D, (map(.y)|add/$n|r4), (map(f)|add/$n|r4), ($r|r4), (if $D>1 then (((($D/($D-1)) * ($c|map(.e*.e)|add))|sqrt)/$n|r4) else null end)]; def grp(f): group_by(f) | map([(.[0]|f)] + st(.m) + (st(.c)|.[3:6])); map(select(.post == 0 and .c != null and .m != null and .a != null and .a < 1 and .m < 1 and .c < 1 and .m > 0)) | map(. + {w: ((.a - .m)*2), dd: (.c - .m)}) | map(. + {tight: (.w <= 0.051), bd: (if .dd < (0 - 0.05) then "a_model_5pp_below" elif .dd < 0 then "b_model_0_5_below" elif .dd <= 0.05 then "c_model_0_5_above" else "d_model_5pp_above" end), hf: (if .d < "2026-12-16" then "H1" else "H2" end)}) | map(. + {q97: (if .c >= 0.97 and .tight and .m >= 0.97 then "c97_m97_tight" elif .c >= 0.97 and .tight then "c97_mlt97_tight_A2" elif .c >= 0.97 then "c97_wide_A2" elif .tight and .m >= 0.97 then "clt97_m97_tight" else "other" end)}) | (map(select(.c >= 0.90 or .m >= 0.90))) as $U | (($U | map(select(.tight)) | grp("band|" + .bd)) + ($U | map(select(.tight)) | grp("band_sp|" + .bd + "|" + .sp)) + ($U | map(select(.tight)) | grp("band_half|" + .bd + "|" + .hf)) + ($U | grp("q97|" + .q97)) + ($U | grp("q97_sp|" + .q97 + "|" + .sp)) + ($U | grp("q97_half|" + .q97 + "|" + .hf))) | .[] | @tsv' R/CLA-116_scripts/panel_trk.jsonl
```

P5. Leg Brier, anchor against model (report 6.1). Columns: key, legs, dates, hit, mean anchor, mean model, Brier anchor, Brier model, difference, SE, dates anchor better:

```
jq -s -r 'def r5: (.*100000|round/100000); def sq: .*.; def bs(f; g): length as $n | (group_by(.d)|map({s: (map(((f - .y)|sq) - ((g - .y)|sq))|add), n: length})) as $c | ($c|length) as $D | (($c|map(.s)|add)/$n) as $dm | [$n, $D, (map(.y)|add/$n|r5), (map(f)|add/$n|r5), (map(g)|add/$n|r5), (map((f - .y)|sq)|add/$n|r5), (map((g - .y)|sq)|add/$n|r5), ($dm|r5), ((((($D/($D-1)) * ($c|map((.s - $dm*.n)|sq)|add))|sqrt)/$n)|r5), ($c|map(select(.s < 0))|length)]; map(select(.post == 0 and .c != null and .m != null and .a != null and .a < 1 and .m < 1 and .c < 1 and .m > 0 and ((.a - .m)*2) <= 0.051 and (.c >= 0.90 or .m >= 0.90))) | (["all"] + bs(.m; .c)), (["H1"] + (map(select(.d < "2026-12-16"))|bs(.m; .c))), (["H2"] + (map(select(.d >= "2026-12-16"))|bs(.m; .c))), (group_by(.sp)[] | [.[0].sp] + bs(.m; .c)), (["flag_over5"] + (map(select((.c - .m) > 0.05))|bs(.m; .c))), (["A2"] + (map(select(.c >= 0.97 and .m < 0.97))|bs(.m; .c))) | @tsv' R/CLA-116_scripts/panel_trk.jsonl
```

The same `bs` runs on stage A output for placed contracts and Dec 26: map rows to `{d, m: .p_anchor, c: .cal_p, y: .result}` with `d` = slate (ledger, after de-duplicating on leg + slate) or game (Dec 26).

P6. Real-ticket summaries (report 6.4) are plain `group_by(.audit_overclaim)` sums over `replay_tickets.jsonl` of `n_legs`, `n_missed`, `exp_miss_model`, `exp_miss_leg`; the per-leg excess SE clusters on `slate`.

P7. Dabble (report 6.6): on `R/CLA-111_scripts/wf_legs.jsonl`, rows with `pm` and `p` in (0, 1), grouped by `date`, slates with 16+ distinct players (`.k | split("|")[1]`), top 16 distinct players by `pm` and by `p`.

## Golden values

| Check | Value |
|---|---|
| Stage A fixtures L01, L02, L03 `p_leg` / source | 0.94 mid; 0.93 mid (both flags); 0.95 `model_cap95` |
| Stage B fixture T02 | `joint_cal` 0.785199, `joint_leg` 0.313132, ratio 2.5076, `WARN_OVERCLAIM`, fair payouts 12.7356 and 31.9354 on $10 |
| Stage C fixtures | `K_nocap` OK 16, `joint_leg` 0.653172; `K_cap_top` capped unit `GM1\|Player 1-0`, GM1 leg is Player 1-2, `joint_leg` 0.639842; `D_6games` OK 16 with 3 per game; `K_10games` `INSUFFICIENT_GAMES` with 10 legs |
| `sets.jsonl` | 385 sets per ranker at 16, 941 at 8; model-ranked 16: 123 perfect, Σ`jc` 165.48, Σ`jm` 119.35; anchor-ranked 16: 156 perfect, Σ`jm` 155.26 |
| Top 16 on 18 slates | model-ranked 269 hits, 6 perfect; anchor-ranked 283 hits, 13 perfect |
| Tracked legs | 9,667; Brier 0.06866 anchor, 0.07305 model; flag band 1,187 at 0.8324; A2 1,543 at 0.9261 |
| Real tickets | 175; flagged 94 with 3,930 legs, 574 missed, 489.18 model, 551.47 anchor; clear 81 with 346 missed, 334.99 and 334.92 |
| Dec 26 | 330 legs anchored at 0.90+, 312 hit; set 15 of 16, `joint_leg` 0.573941 |
| Dec 27 | 1,310 legs; 1,308 on a mid; 446 routed, 3 blocked; 296 anchored at 0.90+ summing to 274.145; set `joint_leg` 0.517114, `joint_cal` 0.556445 |

## Forward test registered for Dec 27

Grade `shadow_legs_2026-12-27.jsonl` when results post: 296 legs with `p_anchor` ≥ 0.90 predict 274.1 hits (fewer than 262 counts against the anchor); the 16-leg set predicts 15.36 hits; 12 A2 legs predict 11.57; 93 routed YES props at 0.90+ predict 85.8.

## Runner notes

- `{early: .[0].slate < "2026-12-14"}` is a jq syntax error; wrap the comparison in parentheses.
- Two stage A bodies chained with `&&` (about 9,600 characters) ran in one call.
- Model-ranked sets depend on tie order: NCAAB `cal_p` takes few distinct values. Against CLA-183's 13 slates this build has 195 hits (192 there) with the same mean model claim, 0.7845.
