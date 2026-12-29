# CLA-757 scripts — cross-sport transfer of CLA-716 leg-selection rules

Worker 6, 2026-12-28 09:21–09:50 PT. `python3` refused in this runner; every number came from the single-line inline `jq` programs below, run with absolute paths. `R` = `/workspace/master-betting/research/claude_architect/reports`, `S` = `R/CLA-757_scripts` (typed in full in the real calls; shell variables are refused). All graded rows filtered to `d <= "2026-12-26"`; `tl.jsonl` has 0 rows with `26DEC2[789]|26DEC3` tickers (checked); the CLA-715 panel is filtered on that token as well. `cwbb` rows (4, out of scope) are excluded.

## Y1 — hit − last-pre-tip mid by sport × class × width × half → `y1_mid_by_sport_width.json`
```
jq -s -c 'def st: length as $n | if $n == 0 then {n:0} else (map(.y - .m)|add) as $sr | (group_by(.g)|map(map(.y - .m)|add|.*.)|add) as $vg | {n:$n, games:(map(.g)|unique|length), dates:(map(.d)|unique|length), hit:((map(.y)|add)/$n*10000|round/10000), mid:((map(.m)|add)/$n*10000|round/10000), gap_mid_pp:(100*$sr/$n*100|round/100), z_mid:(if $vg > 0 then ($sr/($vg|sqrt)*100|round/100) else null end), gap_bid_pp:(100*(map(.y - .b)|add)/$n*100|round/100), gap_ask_pp:(100*(map(.y - .a)|add)/$n*100|round/100), brier_mid:((map((.y - .m)*(.y - .m))|add)/$n*100000|round/100000), brier_ask:((map((.y - .a)*(.y - .a))|add)/$n*100000|round/100000), brier_bid:((map((.y - .b)*(.y - .b))|add)/$n*100000|round/100000)} end; map(select(.d <= "2026-12-26" and .m1 != null and .b1 != null and .a1 != null and .b1 > 0 and .y != null and .m1 >= 0.85 and .m1 < 0.98)) | map({s, d, g, y, a:.a1, b:.b1, m:.m1, w:((.a1 - .b1)*10000|round/10000), cls:(if .s == "ncaab" then ("LINE_" + .side) elif .side == "yes" then "YES_FLOOR" else "NO_CEIL" end), h:(if .d < "2026-12-15" then "H1" else "H2" end)}) | map(. + {wb:(if .w <= 0.02 then "w<=2" elif .w <= 0.04 then "w3-4" else "w>4" end)}) | group_by([.s, .cls, .wb]) | map({s:.[0].s, cls:.[0].cls, wb:.[0].wb, all:st, H1:(map(select(.h == "H1"))|st), H2:(map(select(.h == "H2"))|st)})' R/CLA-688_scripts/p688.jsonl > S/y1_mid_by_sport_width.json
```

## Y2 — long-ticket leg shortfall by sport → `y2_long_ticket_by_sport.jsonl`
```
jq -s -c 'def st: length as $n | if $n == 0 then {n:0} else (map(.y - .a)|add) as $sr | (group_by(.d)|map(map(.y - .a)|add|.*.)|add) as $vd | (group_by(.u)|map(.[0])) as $U | {rows:$n, uniq:($U|length), dates:(map(.d)|unique|length), ask:((map(.a)|add)/$n*1000|round/1000), hit:((map(.y)|add)/$n*1000|round/1000), gap_row_pp:(100*$sr/$n*100|round/100), se_row:(if $vd > 0 then (100*($vd|sqrt)/$n*100|round/100) else null end), gap_uniq_pp:(100*($U|map(.y - .a)|add)/($U|length)*100|round/100), usd:(map(.stake/.L)|add|round)} end; map(select(.d <= "2026-12-26" and .y != null and (.sp != "cwbb"))) | group_by(.tk) | map(select(all(.a != null and .a > 0 and .a < 1))) | map(length as $L | map(. + {L:$L})) | flatten | map(. + {u:(.m + "|" + .s), lb:(if .L <= 20 then "L<=20" else "L21+" end), grp:(if .cls == "PROT_YES" then (if .a >= 0.96 then "PROT96+" else "PROT<96" end) elif .a < 0.85 then "LT85" else ("C_" + .cls) end)}) | group_by([.lb, .sp, .grp]) | map({lb:.[0].lb, sp:.[0].sp, grp:.[0].grp} + st) | .[]' R/CLA-175_scripts/tl.jsonl > S/y2_long_ticket_by_sport.jsonl
```
Attribution: `jq -s -c 'map(select(.lb == "L21+")) | ... group_by(.sp) | map({sp, rows, excess: (map(.rows * (0 - .gap_row_pp)/100)|add)})' S/y2_long_ticket_by_sport.jsonl` → total 179.9; NBA 76.7, NFL 57.6, NCAAB 34.5, NHL 8.7, NCAAF 2.4.

## §4.5 — `*PROT` YES < 96c by sport, game-clustered, leave-worst-game-out (printed, not saved)
```
jq -s -c 'map(select(.d <= "2026-12-26" and .y != null and .cls == "PROT_YES" and .a != null and .a < 0.96)) | group_by(.m + "|" + .s) | map({sp:.[0].sp, g:.[0].g, a:(map(.a)|add/length), y:.[0].y}) | group_by(.sp) | map(. as $R | ($R|group_by(.g)|map({g:.[0].g, s:(map(.y - .a)|add), n:length})) as $G | ($G|map(.s)|add) as $S | ($G|map(.s*.s)|add) as $V | ($G|max_by((0 - .s))) as $worst | {sp:$R[0].sp, n:($R|length), games:($G|length), gap_pp:(100*$S/($R|length)*100|round/100), z_game:($S/($V|sqrt)*100|round/100), worst:$worst.g, gap_ex_worst_pp:(100*($S - $worst.s)/(($R|length) - $worst.n)*100|round/100), z_ex_worst:(($S - $worst.s)/(($V - $worst.s*$worst.s)|sqrt)*100|round/100)})' R/CLA-175_scripts/tl.jsonl
```
Golden: NBA 630 legs, 42 games, −5.49 pp, z −2.59 (ex DEN–LAC −4.31, z −2.62); NFL 76, 7 games, −17.93, z −1.58 (ex NE–KC −10.88, z −1.44). The per-series split (filter ask mean < 0.96 after grouping) gives 624 NBA legs at 0.816 vs 0.872.

## Y3 — top-K sort keys by sport → `y3_topk_by_sport.jsonl`
CLA-716 N2 `pick` def unchanged; pools `sp + "_ALL"` plus `nba_` + cls; K in (6, 10); keys mid, ask, bid, model, model_iso, min_model_mid, mid_iso, mid_shift; keep slates with n == K; paired per-date hit difference against the mid key, t = mean/(sd/sqrt(D)). Input `R/CLA-699_scripts/legs.jsonl`.

## Y4 — tight-mid calibration by mid band → `y4_midband_by_sport.jsonl`
Y1 filter with `.m1 < 0.99`, then `select(.w <= 0.04)`, bands 85–90 / 90–95 / 95–99, `st` with game-clustered z.

## Y5 — reuse by sport → `y5_reuse_by_sport.json`
```
jq -s -c 'map(select(.d <= "2026-12-26" and .y != null and .a != null and .a >= 0.85 and .a < 1 and .sp != "cwbb")) | group_by(.m + "|" + .s) | map({sp:.[0].sp, cls:(if .[0].cls == "PROT_YES" then (if (map(.a)|add/length) >= 0.96 then "PROT96+" else "PROT<96" end) else .[0].cls end), d:.[0].d, a:(map(.a)|add/length), y:.[0].y, r:(map(.tk)|unique|length), usd:(map(.stake)|add)}) | group_by(.sp) | map(...by_r buckets r1 / r2-3 / r4+ with date-clustered z, usd share on r >= 4, same excluding PROT...)' R/CLA-175_scripts/tl.jsonl > S/y5_reuse_by_sport.json
```

## Y6 — Dabble Murphy by league × era → `y6_dabble_by_league.json`
Unique by `key`; era A = date < 2026-11-15; Murphy bins `(p*20)|floor`; constant = in-cell base rate. Stat × side × era split for NHL printed separately (see report §4.9).

## Y7 — placed legs vs as-of mid → `y7_placed_mid_by_sport.jsonl`
```
jq -s -c '<st as Y1 without brier>; map(select(.d <= "2026-12-26" and (.l|test("26DEC2[789]|26DEC3")|not) and .y != null and .a1 != null and .b1 != null and .b1 > 0)) | group_by(.l) | map(.[0]) | map({s, g:(.g // .c), d, y, a:.a1, b:.b1, m:((.a1 + .b1)/2), w:((.a1 - .b1)*10000|round/10000), k:(if .prot then "PROT_" + .cls else .cls end)}) | map(select(.m >= 0.85)) | map(. + {wb:(if .w <= 0.04 then "tight" else "wide" end)}) | group_by([.s, .k, .wb]) | map({s:.[0].s, k:.[0].k, wb:.[0].wb} + st) | map(select(.n >= 15)) | .[]' R/CLA-715_scripts/placed_asof.jsonl > S/y7_placed_mid_by_sport.jsonl
```

## Y8 — class TRAIN/TEST by sport → `y8_class_split_by_sport.jsonl`
Unique legs (`m|s`), ask = max over tickets, `*PROT` excluded, TRAIN d < 2026-12-14, game-clustered z, cells n >= 20.

## Edge-budget arithmetic
`echo '{}' | jq -c '{nba: ((0.816/0.872)|log), nfl: ((0.671/0.851)|log), nfl_three: pow(0.671/0.851;3)}'` → −0.066, −0.238, 0.490.
