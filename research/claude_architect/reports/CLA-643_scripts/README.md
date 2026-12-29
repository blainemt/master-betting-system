# CLA-643 scripts: live and sharp integration for the all-sport booster engine

Run from `/workspace/master-betting`. Every pass is a read-only, one-line jq program over JSON/JSONL files that were already on disk. No SQLite, no network, no orders, no RFQs. `python3 -c "print(1)"` needed approval in this runner, so `cla643_booster_live_gate.py` is a desk-checked prototype that was **never executed**.

Holdout: every graded row is on a game before Dec 27, 2026. The only Dec 28 file read (`data/prewarm_pool/latest_pool.json`, 04:31 PT) holds **quotes only**. No outcome for any game dated Dec 27 or later was opened.

## Inputs reused

| File | From | Used for |
|---|---|---|
| `reports/CLA-635_scripts/st635.jsonl` | CLA-635 | NCAAB Kalshi total legs with First / H (last quote at least 60 min before tip) / Last pre-game mids, widths, quote times |
| `reports/CLA-044_scripts/analysis_2027.jsonl` | CLA-044 | ESPN DraftKings open total (`tot_open`), close total (`ou`), final total (`tot`) per NCAAB game |
| `reports/CLA-641_scripts/tl_lead.jsonl` | CLA-641 | Placed Kalshi ticket-legs Dec 1–25 with `lead` (minutes before tip at placement; negative = after tip), ask, hit |
| `reports/CLA-641_scripts/tips.jsonl` | CLA-641 | Kalshi game code → tip time |
| `reports/CLA-114_scripts/ev.jsonl` | CLA-114 | ESPN NBA status events (type, to-state, ESPN stamp `d`, seen time, prior-10 minutes `b10`) |
| `data/prewarm_pool/latest_pool.json` | prewarm pool 04:31 PT Dec 28 | shadow gate (quotes only) |

## Outputs

| File | What |
|---|---|
| `nc643.jsonl` | 7,246 NCAAB total legs joined to DraftKings open/close. `k` rung, `line` = k − 0.5, `bm` = close − open total, `al` = move aligned with the leg side (+ helps the leg), `dcl` = signed distance of close from the rung, `ok` = rung parse reproduces the outcome (7,246 of 7,246) |
| `p1_book_move_vs_kalshi.json` | Booster band (H mid ≥ 0.85, H and L width ≤ 5c, H ≥ 1 h before tip): hit vs First/H/Last Kalshi mid by aligned book-move bucket, side × bucket and pooled, game-clustered z |
| `p2_wf_book_move_offset.json` | Walk-forward offset `p = clip(hm + b·al/10)`, `b` fit on strictly earlier dates (ridge 5), scored after Dec 7 |
| `p3_quote_age.json` | Hit vs Last mid by minutes between the last Kalshi quote and tip |
| `p4_placed_team_tail_timing.json` | Placed unique team-market legs (first placement) by horizon: live / 0–180 / 180+ min, core sports vs NCAAB |
| `p5_team_tail_by_family_live.json` | Same, core sports only, by sport × family (total NO, total YES, spread) × live/pre |
| `nba_news643.jsonl`, `p6_news_timing.json` | Placed NBA legs joined to 20+ minute players turning Out on either team: news after placement vs within 20 min before vs none |
| `shadow_cla643_pool_20261228_0431.jsonl` | `cla643.booster_engine.live.v1` shadow verdicts for all 171 legs of the Dec 28 04:31 pool |
| `cla643_booster_live_gate.py` | Python port of the gate (unexecuted) |

## Programs (exact bodies as run)

Join (`nc643.jsonl`):

```
cat reports/CLA-044_scripts/analysis_2027.jsonl reports/CLA-635_scripts/st635.jsonl | jq -c -n 'reduce inputs as $r ({G:{},o:[]}; if ($r|has("dayn")) then .G[$r.id] = {to:$r.tot_open, tc:$r.ou, tot:$r.tot} elif ($r.s == "ncaab" and $r.m == "total") then .o += [$r] else . end) | .G as $G | .o[] | . as $x | ($G[$x.g] // null) as $b | select($b != null and $b.to != null and $b.tc != null) | ($x.l|split(":")[0]|split("-")|last|tonumber) as $k | {l, g, d, tip, sd, y, fm, hm, lm, fw, hw, lw, fh, hh, lmin, k:$k, line:($k - 0.5), to:$b.to, tc:$b.tc, tot:$b.tot, bm:($b.tc - $b.to), al:((if .sd == "yes" then 1 else -1 end) * ($b.tc - $b.to)), dcl:((if .sd == "yes" then 1 else -1 end) * ($b.tc - ($k - 0.5))), ok:((if .sd == "yes" then ($b.tot >= $k) else ($b.tot < $k) end) == (.y == 1))}'
```

P1:

```
jq -s -c 'def zc($R; f): (($R|map(f)|add) / ([$R|group_by(.g)[]|(map(f)|add|pow(.;2))]|add|sqrt)*100|round)/100; def r3: .*1000|round/1000; map(select(.hm >= 0.85 and .hw < 0.0501 and .lw < 0.0501 and .hh >= 1)) | map(. + {bk:(if .al <= -2 then "a_dn2+" elif .al <= -1 then "b_dn1" elif .al < 1 then "c_flat" elif .al < 2 then "d_up1" else "e_up2+" end)}) | (group_by([.sd,.bk]) + group_by(.bk)) | map(. as $R | {sd:(if (map(.sd)|unique|length) == 1 then .[0].sd else "all" end), bk:.[0].bk, n:length, g:(map(.g)|unique|length), hit:(map(.y)|add/length|r3), fm:(map(.fm)|add/length|r3), hm:(map(.hm)|add/length|r3), lm:(map(.lm)|add/length|r3), zf:zc($R; .y - .fm), zh:zc($R; .y - .hm), zl:zc($R; .y - .lm), bh:(map(pow(.y-.hm;2))|add/length*10000|round/10000), bl:(map(pow(.y-.lm;2))|add/length*10000|round/10000)})' nc643.jsonl
```

P2:

```
jq -s -c 'map(select(.hm >= 0.85 and .hw < 0.0501 and .lw < 0.0501 and .hh >= 1)) | group_by(.sd) | map(. as $S | (group_by(.d)) as $D | (reduce range(0;$D|length) as $i ({sxy:0,sxx:0,out:[]}; (.sxy/(.sxx+5)) as $b | .out += [$D[$i][] | {g, d, y, hm, al, p:([([(.hm + $b*.al/10), 0.995]|min), 0.01]|max), b:$b}] | .sxy += ($D[$i]|map((.al/10)*(.y-.hm))|add) | .sxx += ($D[$i]|map((.al/10)*(.al/10))|add))) | .out | map(select(.d > "2026-12-07")) as $O | ($O|map(pow(.y-.p;2)-pow(.y-.hm;2))|add/length) as $m | {sd:$S[0].sd, n:($O|length), g:($O|map(.g)|unique|length), days:($O|map(.d)|unique|length), b_final:($O|last|.b), bm:($O|map(pow(.y-.hm;2))|add/length), bp:($O|map(pow(.y-.p;2))|add/length), dB:$m, se:(([$O|group_by(.g)[]|(map(pow(.y-.p;2)-pow(.y-.hm;2)-$m)|add|pow(.;2))]|add|sqrt)/($O|length))})' nc643.jsonl
```

P3: as P1 without the `hh >= 1` filter, bucket `ab` on `lmin` (< 30, 30–90, 90–180, 180+), z against `lm`, plus mean |book move| and the count of adverse moves of 2+ points per bucket.

P4:

```
jq -s -c 'def r3: .*1000|round/1000; map(select(.ser != null and .hit != null and .a != null and .lead != null and (.ser|test("TOTAL|SPREAD|WINMARGIN")))) | map(. + {k:(.m + ":" + .s)}) | group_by(.k) | map(min_by(.lead * -1) as $f | $f + {nt:length}) | map(. + {hz:(if .lead < 0 then "a_live" elif .lead < 180 then "b_0_180" else "c_180+" end), fam:(if .sp == "cbb" then "ncaab" else "core" end), ab:(if .a >= 0.85 then "85+" else "lt85" end)}) | group_by([.fam,.hz]) | map(. as $R | {fam:.[0].fam, hz:.[0].hz, n:length, g:(map(.g)|unique|length), days:(map(.d)|unique|length), hit:(map(.hit)|add/length|r3), a:(map(.a)|add/length|r3), dpp:((map(.hit - .a)|add/length)*1000|round/10), z:(((($R|map(.hit-.a)|add) / ([$R|group_by(.g)[]|(map(.hit-.a)|add|pow(.;2))]|add|sqrt))*100|round)/100), n85:(map(select(.a >= 0.85))|length), hit85:((map(select(.a >= 0.85))|if length > 0 then (map(.hit)|add/length|r3) else null end)), a85:((map(select(.a >= 0.85))|if length > 0 then (map(.a)|add/length|r3) else null end))})' reports/CLA-641_scripts/tl_lead.jsonl
```

`min_by(.lead * -1)` keeps the **earliest** placement of each contract-side (largest lead).

P5: as P4 with `.sp != "cbb"`, family `tot_no` / `tot_yes` / `spr` from the series and side, horizon live/pre, and `miss` vs `expmiss` = Σ(1 − ask).

P6 join (`nba_news643.jsonl`):

```
cat reports/CLA-641_scripts/tips.jsonl reports/CLA-114_scripts/ev.jsonl reports/CLA-641_scripts/tl_lead.jsonl | jq -c -n 'reduce inputs as $r ({T:{},E:{},L:[]}; if ($r|has("ntips")) then .T[$r.g] = ($r.tip[0:19] + "Z" | fromdateiso8601 + 28800) elif ($r|has("tseen")) then (if (($r.to // "")|test("Out")) and ($r.b10 // 0) >= 20 and ($r.ty == "new" or $r.ty == "chg") then .E[($r.t + ":" + ($r.tip|tostring))] += [($r.d // $r.tseen)] else . end) elif ($r.sp == "nba" and $r.ser != null and $r.hit != null and $r.a != null and $r.lead != null) then .L += [$r] else . end) | . as $S | .L[] | . as $x | ($S.T[$x.g] // null) as $tip | select($tip != null and ($x.g|length) == 13) | ($x.g[7:10]) as $ta | ($x.g[10:13]) as $th | ($tip - $x.lead*60) as $pl | ((($S.E[$ta + ":" + ($tip|tostring)] // []) + ($S.E[$th + ":" + ($tip|tostring)] // []))) as $ev | {m:$x.m, s:$x.s, ser:$x.ser, g:$x.g, d:$x.d, a:$x.a, hit:$x.hit, lead:$x.lead, team:($x.ser|test("TOTAL|SPREAD|WINMARGIN")), nev:($ev|length), after:([$ev[] | select(. > $pl and $tip > .)]|length), pre20:([$ev[] | select($pl >= . and . > ($pl - 1200))]|length), before:([$ev[] | select($pl >= .)]|length)}'
```

P6 summary: unique contract-sides (earliest placement), family team / prot / prop_no / prop_yes × news class (after placement, within 20 min before, none), date-clustered by game.

Shadow gate (`shadow_cla643_pool_20261228_0431.jsonl`), exact body:

```
jq -c '(.generated_pt[0:19] + "Z" | fromdateiso8601 + 28800) as $T | .generated_pt as $G | .legs[] | . as $x | (if .leg_type == "prot_yes_floor" then "PROT_YES" elif .leg_type == "team_total_no" then "TAIL_TOTAL_NO" elif .leg_type == "team_total_yes" then "TOTAL_YES_FLOOR" elif .leg_type == "spread_no" then "ALT_SPREAD_NO" else "OTHER" end) as $fam | (((.side_ask // 0) + (.side_bid // 0)) / 2) as $mid | (((.start_utc // "")[0:19] + "Z" | fromdateiso8601? // null)) as $st | {schema:"cla643.booster_engine.live.v1", build_pt:$G, ticker, side, sport, game_key, fam:$fam, leg_type, ask:.side_ask, bid:.side_bid, width:.spread, mid:$mid, sharp_p, sharp_source, sharp_books, sharp_age_min, book_stamp:(.book_last_update // null), lead_min:(if $st == null then null else (($st - $T)/60|round) end), phase, injury_status, protected} | . + {block:([ (if .sport == "NCAAB" then "B_NCAAB" else empty end), (if .fam == "PROT_YES" and 0.96 > .ask then "B_PROT_LT96" else empty end), (if .fam == "PROT_YES" and .protected != true then "B_PROT_FLAG_FALSE" else empty end), (if .phase != "pregame" then "B_LIVE_IN_PREGAME_COMBO" else empty end), (if .lead_min != null and 0 > .lead_min then "B_STARTED" else empty end), (if (.injury_status // "") | test("Out|Doubtful") then "B_OWN_STATUS" else empty end)]), hold:([ (if (.width // 1) > 0.0401 then "H_WIDE_GT4C" else empty end), (if .ask == null or .bid == null or .bid == 0 then "H_NO_TWO_SIDED_QUOTE" else empty end)]), flag:([ (if .book_stamp == null then "F_NO_BOOK_STAMP" else empty end), (if (.sharp_source // "") | test("model") then "F_SHARP_DERIVED" else empty end), (if .sharp_p != null and ((.sharp_p - .mid)|fabs) > 0.05 then "F_SHARP_DISAGREE_5C" else empty end), (if .ask != null and .ask > 0.985 then "F_MAKER_RISK_99C" else empty end), (if .fam == "ALT_SPREAD_NO" then "F_SHADOW_ONLY_FAMILY" else empty end), (if (.injury_status // "") | test("Questionable|Day") then "F_OWN_QUESTIONABLE" else empty end)])} | . + {verdict:(if (.block|length) > 0 then "BLOCK" elif (.hold|length) > 0 then "HOLD_REQUOTE" elif .fam == "ALT_SPREAD_NO" then "SHADOW_ONLY" elif .fam == "TAIL_TOTAL_NO" and .ask >= 0.85 then "ELIGIBLE_BOOSTER" elif .fam == "PROT_YES" then "ELIGIBLE_ANCHOR" else "ELIGIBLE_FILLER" end), p_leg:.mid}' data/prewarm_pool/latest_pool.json
```

The pool has no exposure, book-stamp, news or live fields, so this stage covers G0 (partly), G1 and the G2 flag only. The jq stage does not check YES-only series (the pool had none); the Python port does.

Summary:

```
jq -s -c '{n:length, verdict:(group_by(.verdict)|map([.[0].verdict,length])), fam_verdict:(group_by([.fam,.verdict])|map([.[0].fam,.[0].verdict,length])), blocks:([.[].block[]]|group_by(.)|map([.[0],length])), holds:([.[].hold[]]|group_by(.)|map([.[0],length])), flags:([.[].flag[]]|group_by(.)|map([.[0],length])), lead:(map(.lead_min)|[min,max])}' shadow_cla643_pool_20261228_0431.jsonl
```

## Check values

- `nc643.jsonl`: 7,246 legs, 697 games, Dec 3–23; rung parse reproduces 7,246 of 7,246 outcomes from the final total.
- P1 booster band: 3,379 legs. P2: NO dB +0.00037 (SE 0.00033, n 1,126); YES dB +0.00016 (SE 0.00020, n 1,197).
- P4 core live: 105 unique legs, 0.838 vs 0.868.
- Shadow: 171 legs → BLOCK 109 (`*PROT` under 96c), HOLD_REQUOTE 17 (width over 4c), SHADOW_ONLY 20 (alt-spread NO), ELIGIBLE_BOOSTER 11, ELIGIBLE_FILLER 14. `F_NO_BOOK_STAMP` on 171 of 171.

## Runner notes

- `python3 -c` needed approval; nothing here is Python-executed.
- The earliest-placement dedup uses `min_by(.lead * -1)`; `max_by(.lead)` is equivalent and is what P6 uses.
- The pool's `sharp_age_min` is the cache-file age (CLA-635), and team legs carry `sharp_source = odds_api_spreads:ml_margin_model` (a derived number, not a book quote).
