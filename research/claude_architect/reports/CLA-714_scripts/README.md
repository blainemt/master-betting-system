# CLA-714 scripts (inline jq; `python3` needs approval in this runner)

Report: `../cla-714_implementation_prototype_follow_through_on_report_cla_664_li.md`. Research only. No SQLite opened, no RFQ, no order, no Dec 27+ result read (every tracker quote is filtered to `logged_at < 2026-12-27`, and the placed-leg ledger ends Dec 25).

`R` = `/workspace/master-betting/research/claude_architect/reports`, `S` = `R/CLA-714_scripts`. Type paths in full when pasting. Every program is one line.

Inputs:
- `research/loss_autopsy/legs_all.jsonl`: 8,440 placed ticket-legs, 224 tickets, Dec 1–25 (ask = fill ask; `placed` stamp; result).
- `research/forward_tracker/log.jsonl`: hourly tracker quotes (ask, bid, cal_p, tip). Only rows for placed legs are extracted.
- `R/CLA-645_scripts/e645.jsonl`: the CLA-664 tracker panel (first/last pre-tip quote + outcome), for P4/P5.

Clock: tracker `logged_at`, tracker `tip` and ledger `placed` are all `-08:00`; each is parsed by replacing `-08:00` with `Z`, so all three share one shifted clock and differences are exact. 849 ledger rows carry a date only (no time) and get `pt = null`.

## X1 placed-leg patterns and quote extract
```
jq -r '"\"leg\":\"" + .ticker + ":" + .side + "\""' /workspace/master-betting/research/loss_autopsy/legs_all.jsonl | sort -u > S/placed_leg_patterns.txt
grep -h -F -f S/placed_leg_patterns.txt /workspace/master-betting/research/forward_tracker/log.jsonl | jq -c 'select(.logged_at < "2026-12-27") | {l:.leg, t:(.logged_at|sub("-08:00";"Z")|fromdateiso8601), a:.ask, b:.bid, c:.cal_p, tip:(.tip|sub("-08:00";"Z")|fromdateiso8601), s:.sport, mk:.market, g:.game_id}' > S/placed_leg_quotes.jsonl
```
Check: 4,838 patterns; 16,293 quotes on 2,457 legs; no quote stamped at or after its tip (the tracker stops at tip).

## X2 as-of join (`placed_join.jsonl`, 8,440 rows)
```
cat S/placed_leg_quotes.jsonl /workspace/master-betting/research/loss_autopsy/legs_all.jsonl | jq -n -c 'reduce inputs as $x ({q:{},r:[]}; if $x.l then .q[$x.l] += [[$x.t,$x.a,$x.b,$x.c,$x.tip]] else .r += [$x] end) | .q as $Q | .r[] | (.ticker + ":" + .side) as $k | (if (.placed|length) > 10 then (.placed|sub("\\.[0-9]+";"")|sub("-08:00";"Z")|fromdateiso8601) else null end) as $pt | (($Q[$k] // []) | sort_by(.[0])) as $hist | (if $pt then ($hist | map(select(.[0] <= $pt + 60)) | last) else null end) as $asof | ($hist | map(select(.[0] < .[4])) | last) as $last | {combo, date:.slate_date, tag, pt:$pt, s:.sport, side, k:$k, prot:(.ticker|test("PROT")), mk:.market, ask:.ask, cal:.cal_p, res:.result, y:(if .result == "hit" then 1 elif .result == "miss" then 0 else null end), tw:.ticket_won, nl:.ticket_n_legs, nm:.ticket_n_missed, pnl:.ticket_pnl, ev:.event_id, pl:(.player // .team), nh:($hist|length), qa:($asof[1] // null), qb:($asof[2] // null), qc:($asof[3] // null), qage:(if $asof then (($pt - $asof[0])/60|round) else null end), tip:($hist[0][4] // null), la:($last[1] // null), lb:($last[2] // null), lt:($last[0] // null)}' > S/placed_join.jsonl
```
Check: 3,887 rows with an as-of quote; 3,874 graded; median quote age 60 min.

## Shared cell (paste where `cell(f)` appears)
`def r3: (. * 1000 | round / 1000); def cell(f): (map(.y - f) | add / length) as $r | {n:length, g:(map(.ev)|unique|length), hit:(map(.y)|add/length|r3), p:(map(f)|add/length|r3), r:($r|r3), se:(((group_by(.ev)|map((map(.y - f - $r)|add) as $s | $s*$s)|add)|sqrt)/length|r3)};` SE is clustered by game (`ev`; `g` for e645).

## P1 placed gate replay, ticket-leg weighted (`p1_placed_gate_replay.json`)
```
jq -s -c '<cell> map(select(.y != null and .ask != null and .qa != null and .qage <= 180)) | map(. + {m:((.qa+.qb)/2), bq:(if .qb < 0.30 then "ONE_SIDED" elif (.qa-.qb) > 0.0501 then "WIDE" else "CLEAN" end), ip:(.tip != null and .pt >= .tip)}) | map(. + {act:(if .ip then "BLOCK_PHASE" elif .bq != "CLEAN" then "BLOCK_BOOK" elif (.prot and .side == "yes" and 0.9599 > .m) then "FAIL_PROT96" elif 0.8999 > .m then "FAIL_FLOOR" elif .qa >= 0.985 then "FAIL_CAP98" else "PASS" end)}) | {n:length, by_act:[group_by(.act)[] | {act:.[0].act} + cell(.ask) + {mid:(map(.m)|add/length|r3), r_mid:(map(.y - .m)|add/length|r3), bri_ask:(map((.ask-.y)*(.ask-.y))|add/length*10000|round/10000), bri_mid:(map((.m-.y)*(.m-.y))|add/length*10000|round/10000)}], by_s_act:[group_by([.s,.act])[] | {s:.[0].s, act:.[0].act} + cell(.ask) + {r_mid:(map(.y - .m)|add/length|r3)}], all:(cell(.ask) + {r_mid:(map(.y - .m)|add/length|r3)}), fill_vs_tracker_ask:(map(.ask - .qa)|add/length|r3)}' S/placed_join.jsonl > S/p1_placed_gate_replay.json
```
Check: n 3,167; all r −0.030 (SE 0.014), r_mid −0.017; BLOCK_PHASE n 198 r −0.067.

## P2 unique pregame placed legs by mid band and model edge (`p2_placed_unique_bands_edge.json`)
Same filter plus `.cal != null`, drop in-play, `group_by(.k) | map(.[0])`, then `cell(.m)` by mid band (<.80, .80–.85, .85–.90, .90–.93, .93–.96, .96+), by `cal − m` bucket (≤ .01, .01–.03, > .03) and by [sport, side, prot]. Check: 1,368 legs; cal > mid + 3 pts: n 185, r vs mid −0.022 (SE 0.044), r vs cal −0.090.

## P3 ticket grouping (`p3_ticket_level.json`)
Per combo: coverage, in-play count, products of fill ask and of (mid or ask). Check: 215 tickets, 4 ledger wins, exp_ask 6.93.

## P4/P5 width (`p4_p5_width.json`, input e645)
```
jq -s -c '<cell with .g> map(. + {m0:((.a0+.b0)/2), m1:((.a1+.b1)/2), w0:(.a0-.b0), w1:(.a1-.b1)}) | map(. + {G:(.b1 > 0.299 and 0.0501 > .w1 and .m1 > 0.8999 and 0.985 > .a1)}) | . as $X | {p4_split:[$X | map(select(.a0 > 0.8999 and 0.995 > .a0 and 0.0801 > .w0 and .b0 > 0.299)) | map(. + {wb:(if 0.0501 > .w0 then "w0_le5" else "w0_6_8" end)}) | group_by([.s,.wb,.G])[] | {s:.[0].s, wb:.[0].wb, G:.[0].G} + cell(.a0) + {r_m1:(map(.y - .m1)|add/length|r3)}], p4_policy:[ ...requote_wide_only uses p = a0 if w0 <= 5c else m1, keeps (w0 <= 5c or G); requote_all keeps G with p = m1... ], p5_width:[$X | map(select(.b1 > 0.299 and .m1 > 0.8999 and 0.985 > .a1 and 0.0801 > .w1)) | map(. + {wc:((.w1*100)|round)}) | group_by([.s,.wc])[] | {s:.[0].s, w:.[0].wc} + cell(.m1) + {r_a1:(map(.y - .a1)|add/length|r3)}]}' R/CLA-645_scripts/e645.jsonl > S/p4_p5_width.json
```
Check: requote_wide_only n 6,613 r −0.009 Brier 0.0633; requote_all n 5,100 r +0.003 Brier 0.0588.

## P6 / P6b CLV on placed waves (`p6_clv_waves_inplay.json`, `p6b_clv_strict.json`)
x = last clean pre-tip mid − fill ask, z = y − fill ask. P6b keeps only legs whose last tracker quote is at least 10 min after placement. Waves = `tag` with ≥ 8 legs. Check (P6b): 1,916 legs, mean x −0.007, mean z −0.030, 93 waves, corr 0.217.

## P7 reuse (`p7_reuse.json`)
Unique pregame legs by number of distinct tickets carrying them. Check: 10+ tickets: 10 legs, 6 games, hit 0.40, mid 0.774.

## S2 v2 shadow stage (writes `shadow_v2_placed_dec01_25.jsonl`, schema `cla714.gate_leg.v2`, floor 0.85)
```
jq -s -c 'def r3: (. * 1000 | round / 1000); def bq(b;a): if b == null or a == null then "NO_BOOK" elif b < 0.29999 then "ONE_SIDED" elif (a - b) > 0.0501 then "WIDE" else "CLEAN" end; def cls: (.k|split(":")|.[0]|split("-")|.[0]) as $s | if ($s|test("PROT")) then (if .side == "yes" then "prot_yes" else "prop_no" end) elif ($s|test("PTS|REB|AST|3PT|STL|BLK|SOG|GOAL|SAVE|YDS|REC|TD")) then (if .side == "yes" then "prop_yes_unprot" else "prop_no" end) else "game_" + .side end; map(select(.res != "void")) | group_by([.date,.k]) | map(sort_by(.pt // 0) | reduce .[] as $x ({s:[], o:[]}; .o += [$x + {rr:(.s - [$x.combo] | length)}] | .s = (.s + [$x.combo] | unique)) | .o[]) | .[] | (.qa != null and .qage != null and .qage <= 180) as $ok | (.tip != null and .pt != null and .pt >= .tip) as $ip | (if $ok then .qb else null end) as $b | (if $ok then .qa else null end) as $a | (if $b != null then ($a + $b)/2 else null end) as $m | cls as $c | (if $ip then "BLOCK_PHASE" elif ($ok|not) then "NO_QUOTE" elif bq($b;$a) != "CLEAN" then "BLOCK_BOOK" elif $m < ((if $c == "prot_yes" then 0.96 else 0.85 end) - 0.0001) then "FAIL_FLOOR" elif $a > 0.9849 then "FAIL_CAP98" elif .rr >= 3 then "EXPOSURE_SWITCH" else "PASS" end) as $act | {schema:"cla714.gate_leg.v2", combo, tag, date, leg:.k, sport:.s, cls:$c, event:.ev, player_or_team:.pl, t_submit:.pt, start_ts:.tip, start_source:"tracker_tip", phase_at_submit:(if $ip then "IN_PLAY" else "PREGAME" end), quote_age_min:(if $ok then .qage else null end), quote_source:"forward_tracker", bid_submit:$b, ask_submit:$a, book_submit:bq($b;$a), mid_submit:($m|if . == null then null else r3 end), p_leg:($m|if . == null then null else r3 end), fill_ask:.ask, model_p:.cal, model_gap:(if $m != null and .cal != null then (.cal - $m|r3) else null end), model_gap_flag:($m != null and .cal != null and (.cal - $m) >= 0.0299), news_state:"NOT_EVALUATED", sharp_state:"NOT_EVALUATED", open_tickets_with_leg:.rr, floor:0.85, kalshi_eligible:(.s != "cbb"), action:$act, y}' S/placed_join.jsonl > S/shadow_v2_placed_dec01_25.jsonl
```
Check: 8,392 rows; PASS 1,813; NO_QUOTE 5,001; every one of 1,231 `prot_yes` rows is NO_QUOTE. Summaries: `s2_shadow_v2_summary.json`, `s2b_gap_and_tickets.json`.

## T1 fixture check of the gate decision order (jq mirror of `gate_leg_v2`)
```
jq -s -c 'def gate: if (.age_s == null or .bid == null or .ask == null) then "NO_QUOTE" elif .age_s > 60 then "HOLD_REQUOTE" elif .phase == "IN_PLAY" then "BLOCK_PHASE" elif .phase != "PREGAME" then "HOLD_REQUOTE" elif (.bid < 0.29999 or (.ask - .bid) > 0.0501) then "BLOCK_BOOK" elif (.news == "FRESH_NEWS" or (.req_news and .news == "NOT_EVALUATED")) then "HOLD_REQUOTE" elif .sharp == "STALE_KALSHI" then (if .polls >= 2 then "FAIL_STALE" else "HOLD_REQUOTE" end) elif ((.bid + .ask)/2) < ((if .cls == "prot_yes" then ([.floor, 0.96]|max) else .floor end) - 0.0001) then "FAIL_FLOOR" elif .ask > 0.9849 then "FAIL_CAP98" elif .reuse >= 3 then "EXPOSURE_SWITCH" else "PASS" end; map({id, expect, got:gate}) | {n:length, pass:(map(select(.expect == .got))|length), fails:map(select(.expect != .got))}' S/fixtures_gate_v2.jsonl
```
Result: `{"n":20,"pass":20,"fails":[]}`.

## Python parity (not executed)
`cla714_gate_v2.py test` runs the same 20 fixtures plus inline tests for book quality, leg class, as-of lookup, ticket audit and the Dabble 16 picker. `cla714_gate_v2.py placed --in S/placed_join.jsonl --out x.jsonl` should match S2 row for row after `jq -S -c .` normalisation. Known difference to check first: the Python leg-class keyword list and the jq regex are the same list; the Python exposure rank counts distinct earlier combos per (date, leg), as S2 does.
