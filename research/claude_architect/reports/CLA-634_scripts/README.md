# CLA-634 scripts: MLB-06 umpire x Kalshi steam / timing / live

Built 2026-12-28 by Claude Architect Worker 7. Report: `../cla-634_live_and_sharp_market_integration_umpire_called_strike_tende.md`.
Every number came from the inline jq programs below (python3 needed approval in this runner). `R` = `/workspace/master-betting/research/claude_architect/reports`, `S` = `R/CLA-634_scripts`. Use absolute paths in practice.

## Files

| File | Rows | What |
|---|---:|---|
| `l634.jsonl` | 28,034 | CLA-629 `k_path_2026.jsonl` (Kalshi KXMLBKS YES rungs, bid/ask at 6h, 60m, pre) joined on game_pk to CLA-355 `st355.jsonl` umpire z/tier/hp. Fields: d, m, gp, pid, r, y, bp, ap, a60, a6, b6, mins (pre quote minutes before tip), nc, z, tier, hp, mp, wp, m6, w6 |
| `out_a_steam_on_z.jsonl` | 6 | steam (pre mid - 6h mid) and residuals on z by sample |
| `out_b_assign_status.jsonl` | 4 | rated vs U0/U1/X: hit-mid and abs steam |
| `out_c_level_absorption.json` | 1 | FBQ-822: logodds(mid)-logodds(base) on umpire shift |
| `out_d_split_half_oneday.json` | 1 | 2025-07-04 takes: early/late CSAE per game |
| `out_e_85c_cells.jsonl` | 2 | 85c+ YES floors / NO ceilings by tier, steam, tier x steam (tiers relabelled favours=P against=H for NO) |
| `out_f_continuation.json` | 1 | y-mp on steam, by umpire agreement, interaction |
| `out_g_timing_brier.json` | 1 | Brier gain 6h->pre by umpire group; U0/U1 85c cells |
| `out_h_walkforward.json` | 1 | month-ahead fits: mid+steam, mid+ump, mid+both |
| `out_i_window_split_calib.json` | 1 | 6h->60m vs 60m->pre ask move on z; 85c calibration |

## Programs (each run as one line)

Join:
```
cat R/CLA-355_scripts/st355.jsonl R/CLA-629_scripts/k_path_2026.jsonl | jq -n -c 'reduce inputs as $r ({u:{}, l:[]}; if ($r|has("gp")) then .u[($r.gp|tostring)] = {z:$r.z, tier:$r.tier, hp:$r.hp} else .l += [$r] end) | .u as $U | .l[] | . as $r | ($U[($r.game_pk|tostring)] // {z:null,tier:"X",hp:null}) as $g | {d:.date, m:.date[0:7], gp:.game_pk, pid:.pitcher, r:.rung, y:.y, bp:.yes_bid_pre, ap:.yes_ask_pre, a60:.yes_ask_60m, a6:.yes_ask_6h, b6:.yes_bid_6h, mins:((.tip_ts - .quote_ts)/60), nc:.n_pre_candles, z:$g.z, tier:$g.tier, hp:$g.hp} | . + {mp:((.bp + .ap)/2), wp:(.ap - .bp), m6:(if .a6 != null and .b6 != null then (.a6 + .b6)/2 else null end), w6:(if .a6 != null and .b6 != null then (.a6 - .b6) else null end)}' > S/l634.jsonl
```

Shared definitions used below (paste at the start of each program as needed):
```
def r4: (. * 10000 | round) / 10000; def cl($p): if $p < 0.02 then 0.02 elif $p > 0.98 then 0.98 else $p end; def lo($p): (cl($p) / (1 - cl($p))) | log; def ols: (map(.x)|add/length) as $mx | (map(.e)|add/length) as $me | (map((.x - $mx) * (.x - $mx))|add) as $sxx | (map((.x - $mx) * (.e - $me))|add) as $sxy | ($sxy / $sxx) as $b | ($me - $b * $mx) as $a | (group_by(.d) | map(map((.x - $mx) * (.e - $a - $b * .x)) | add) | map(. * .) | add | sqrt) as $rt | {n: length, dates: (group_by(.d)|length), b: ($b | r4), se: ($rt / $sxx | r4), z: (($b / ($rt / $sxx)) | r4), mean_e: ($me|r4)}; def cse: (map(.e) | add / length) as $m | length as $n | (group_by(.d) | map((map(.e) | add) - (length * $m)) | map(. * .) | add | sqrt) / $n;
```

a (`jq -s -c '<defs> <body>' S/l634.jsonl > S/out_a_steam_on_z.jsonl`):
```
map(select(.m6 != null and .wp <= 0.05 and .w6 <= 0.05 and .z != null and (.tier == "P" or .tier == "H" or .tier == "N"))) as $R | [["all", $R], ["floors_mp_ge_0.80", ($R|map(select(.mp >= 0.8)))], ["mid_band_0.25_0.75", ($R|map(select(.mp >= 0.25 and .mp <= 0.75)))], ["ceil_mp_le_0.20", ($R|map(select(.mp <= 0.2)))], ["H1_Mar_Jun", ($R|map(select(.m <= "2026-06")))], ["H2_Jul_Sep", ($R|map(select(.m > "2026-06")))]] | map(.[0] as $k | .[1] as $S | {k: $k, steam_pp_on_z: ($S | map({x: .z, e: ((.mp - .m6) * 100), d}) | ols), steam_logodds_on_z: ($S | map({x: .z, e: (lo(.mp) - lo(.m6)), d}) | ols), resid_pre_pp_on_z: ($S | map({x: .z, e: ((.y - .mp) * 100), d}) | ols), resid_6h_pp_on_z: ($S | map({x: .z, e: ((.y - .m6) * 100), d}) | ols)}) | .[]
```

b (`> S/out_b_assign_status.jsonl`):
```
map(select(.wp <= 0.05 and .ap != null)) | map(. + {ind: (if .tier == "P" or .tier == "H" or .tier == "N" then "rated" else .tier end)}) | group_by(.ind) | map({ind: .[0].ind, n: length, games: (map(.gp)|unique|length), mean_mins_before: (map(.mins)|add/length|r4), m6_null_share: ((map(select(.m6 == null))|length)/length|r4), hit: (map(.y)|add/length|r4), mid: (map(.mp)|add/length|r4), hit_minus_mid_pp: ((map(.y - .mp)|add/length)*100|r4), se_pp: (map({e: (.y - .mp), d})|cse*100|r4), abs_steam_pp: (map(select(.m6 != null)) | map((.mp - .m6)|fabs)|add/length*100|r4)}) | .[]
```

c (`jq -R -s -c '<defs> <body>' research/freebuff_runs/fbq822_reddit_bum_umpire_skill_mlb_preds.csv > S/out_c_level_absorption.json`; ols without mean_e):
```
split("\n") | map(split(",")) | map(select(length > 19 and .[0] == "F3" and .[10] != "" and .[12] != "" and .[16] != "")) | map({d: .[1], side: .[6], base: (.[10]|tonumber), sell: (.[12]|tonumber), mid: (.[16]|tonumber), y: (.[19]|tonumber)}) | map(. + {sh: (lo(.sell) - lo(.base)), gap: (lo(.mid) - lo(.base))}) as $R | {rows: ($R|length), sd_shift: ($R | (map(.sh)|add/length) as $m | (map((.sh - $m)*(.sh - $m))|add/length|sqrt) | r4), mean_abs_shift: ($R|map(.sh|fabs)|add/length|r4), absorb_all: ($R | map({x: .sh, e: .gap, d}) | ols), absorb_yes: ($R | map(select(.side == "yes")) | map({x: .sh, e: .gap, d}) | ols), absorb_no: ($R | map(select(.side == "no")) | map({x: .sh, e: .gap, d}) | ols), absorb_H1: ($R | map(select(.d[0:7] <= "2026-06")) | map({x: .sh, e: .gap, d}) | ols), absorb_H2: ($R | map(select(.d[0:7] > "2026-06")) | map({x: .sh, e: .gap, d}) | ols)}
```

d (`jq -s -c '...' R/CLA-095_scripts/takes_scored_logo_20250704.jsonl > S/out_d_split_half_oneday.json`):
```
def r4: (. * 10000 | round) / 10000; def corr($xs; $ys): ($xs|add/length) as $mx | ($ys|add/length) as $my | ([range(0; $xs|length)] | map(($xs[.] - $mx) * ($ys[.] - $my)) | add) as $c | ($xs | map((. - $mx)*(. - $mx)) | add) as $vx | ($ys | map((. - $my)*(. - $my)) | add) as $vy | $c / (($vx * $vy)|sqrt); map(select(.ok == 1 and .p != null)) | map(. + {late: ((.inn|tonumber) >= 5), close: (.d|fabs <= 3)}) | group_by(.gp) | map({gp: .[0].gp, n_e: (map(select(.late|not))|length), n_l: (map(select(.late))|length), ce_e: (map(select(.late|not)) | map(.cs - .p) | add), ce_l: (map(select(.late)) | map(.cs - .p) | add), bn_e: (map(select((.late|not) and .close))|length), bn_l: (map(select(.late and .close))|length), v_e: (map(select(.late|not)) | map(.p * (1 - .p)) | add), v_l: (map(select(.late)) | map(.p * (1 - .p)) | add)}) | {games: length, takes_per_half: [(map(.n_e)|add/length|r4), (map(.n_l)|add/length|r4)], close_takes_per_half: [(map(.bn_e)|add/length|r4), (map(.bn_l)|add/length|r4)], binom_var_per_half: [(map(.v_e)|add/length|r4), (map(.v_l)|add/length|r4)], obs_var_early: (map(.ce_e) | (add/length) as $m | map((. - $m)*(. - $m)) | add/(length-1) | r4), obs_var_late: (map(.ce_l) | (add/length) as $m | map((. - $m)*(. - $m)) | add/(length-1) | r4), split_half_corr: (corr(map(.ce_e); map(.ce_l)) | r4), rows: map({gp, e: (.ce_e|r4), l: (.ce_l|r4), n_e, n_l})}
```

e (`> S/out_e_85c_cells.jsonl`):
```
def cell: {n: length, games: (map(.gp)|unique|length), hit: (map(.h)|add/length|r4), mid: (map(.q)|add/length|r4), hit_minus_mid_pp: ((map(.h - .q)|add/length)*100|r4), se_pp: (map({e: (.h - .q), d})|cse*100|r4)}; map(select(.m6 != null and .wp <= 0.05 and .w6 <= 0.05 and (.tier == "P" or .tier == "H" or .tier == "N"))) | map(. + {st: (if (.mp - .m6) >= 0.01 then "up" elif (.mp - .m6) <= -0.01 then "down" else "flat" end)}) | [(map(select(.ap >= 0.85)) | map(. + {cls: "YES_floor_ask85", h: .y, q: .mp, ust: .st})), (map(select((1 - .bp) >= 0.85)) | map(. + {cls: "NO_ceiling_ask85", h: (1 - .y), q: (1 - .mp), ust: (if .st == "up" then "down" elif .st == "down" then "up" else "flat" end), tier: (if .tier == "P" then "H" elif .tier == "H" then "P" else "N" end)}))] | map(. as $S | {cls: $S[0].cls, all: ($S|cell), by_tier: ($S | group_by(.tier) | map({tier: .[0].tier} + cell)), by_steam: ($S | group_by(.ust) | map({steam_toward_leg: .[0].ust} + cell)), tier_x_steam: ($S | group_by([.tier, .ust]) | map({tier: .[0].tier, steam_toward_leg: .[0].ust} + cell))}) | .[]
```

f (`> S/out_f_continuation.json`; ols without dates/mean_e):
```
map(select(.m6 != null and .wp <= 0.05 and .w6 <= 0.05 and .z != null and (.tier == "P" or .tier == "H" or .tier == "N"))) | map(. + {dm: (.mp - .m6), e: (.y - .mp)}) | map(. + {agree: (((.dm > 0) and (.z > 0)) or ((.dm < 0) and (.z < 0)))}) | {continuation_all: (map({x: .dm, e: .e, d}) | ols), continuation_agree: (map(select(.agree)) | map({x: .dm, e: .e, d}) | ols), continuation_disagree: (map(select((.agree|not) and .dm != 0)) | map({x: .dm, e: .e, d}) | ols), interaction_dm_times_z: (map({x: (.dm * .z), e: .e, d}) | ols), extreme_tiers_only: (map(select(.tier != "N")) | map({x: .dm, e: .e, d}) | ols), dm_sd_pp: (map(.dm) | (add/length) as $m | map((. - $m)*(. - $m)) | add/length | sqrt * 100 | r4), share_moved_1c: ((map(select((.dm|fabs) >= 0.01))|length)/length|r4)}
```

g (`> S/out_g_timing_brier.json`):
```
def r6: (. * 1000000 | round) / 1000000; def cm: (map(.e) | add / length) as $m | length as $n | {mean: ($m|r6), se: ((group_by(.d) | map((map(.e) | add) - (length * $m)) | map(. * .) | add | sqrt) / $n | r6), n: $n}; map(select(.m6 != null and .wp <= 0.05 and .w6 <= 0.05)) | map(. + {g: (if .tier == "P" or .tier == "H" then "extreme" elif .tier == "N" then "neutral" else "unassigned_or_unrated" end), e: (((.y - .m6) * (.y - .m6)) - ((.y - .mp) * (.y - .mp)))}) | {brier_gain_6h_to_pre: (group_by(.g) | map({g: .[0].g} + cm)), extreme_minus_neutral_pp_of_brier: ((map(select(.g == "extreme")) | cm.mean) - (map(select(.g == "neutral")) | cm.mean) | r6), u0_floors85: (map(select((.tier == "U0" or .tier == "U1") and .ap >= 0.85)) | {n: length, hit: (map(.y)|add/length|r4), mid: (map(.mp)|add/length|r4)}), u0_ceil85: (map(select((.tier == "U0" or .tier == "U1") and (1 - .bp) >= 0.85)) | {n: length, hit: (map(1 - .y)|add/length|r4), mid: (map(1 - .mp)|add/length|r4)})}
```

h (`> S/out_h_walkforward.json`; cl here clips at 0.005/0.995):
```
def fit2($R): ($R | map(.dm * .dm)|add) as $dd | ($R | map(.dm * .z)|add) as $dz | ($R | map(.z * .z)|add) as $zz | ($R | map(.dm * .e)|add) as $de | ($R | map(.z * .e)|add) as $ze | ($dd * $zz - $dz * $dz) as $det | {a: (($zz * $de - $dz * $ze) / $det), b: (($dd * $ze - $dz * $de) / $det)}; def fit1($R; f): ($R | map((.|f) * (.|f))|add) as $s | ($R | map((.|f) * .e)|add) as $t | ($t / $s); map(select(.m6 != null and .wp <= 0.05 and .w6 <= 0.05 and .z != null and (.tier == "P" or .tier == "H" or .tier == "N"))) | map(. + {dm: (.mp - .m6), e: (.y - .mp)}) as $A | ($A | map(.m) | unique) as $M | [$M[2:][] as $m | ($A | map(select(.m < $m))) as $tr | ($A | map(select(.m == $m))) as $te | fit2($tr) as $c2 | fit1($tr; .dm) as $cd | fit1($tr; .z) as $cz | ($te | map({d, bm: ((.y - .mp) * (.y - .mp)), bs: ((.y - cl(.mp + $cd * .dm)) | . * .), bu: ((.y - cl(.mp + $cz * .z)) | . * .), bb: ((.y - cl(.mp + $c2.a * .dm + $c2.b * .z)) | . * .), b6: ((.y - .m6) * (.y - .m6))})) as $S | {m: $m, n: ($te|length), theta_steam: ($cd|r6), theta_ump_pp_per_sd: ($cz * 100 | r6), both: {a: ($c2.a|r6), b_pp: ($c2.b * 100|r6)}, brier_mid: ($S|map(.bm)|add/length|r6), d_steam: ($S|map(.bm - .bs)|add/length|r6), d_ump: ($S|map(.bm - .bu)|add/length|r6), d_both: ($S|map(.bm - .bb)|add/length|r6), d_6h_vs_pre: ($S|map(.b6 - .bm)|add/length|r6)}] | {folds: ., pooled: (map(.n) as $n | {n: ($n|add), d_steam: ((map(.d_steam * .n)|add) / ($n|add) | r6), d_ump: ((map(.d_ump * .n)|add) / ($n|add) | r6), d_both: ((map(.d_both * .n)|add) / ($n|add) | r6), folds_steam_pos: (map(select(.d_steam > 0))|length), folds_ump_pos: (map(select(.d_ump > 0))|length), folds_both_pos: (map(select(.d_both > 0))|length)})}
```

i (`> S/out_i_window_split_calib.json`):
```
map(select(.a60 != null and .a6 != null and .wp <= 0.05 and .w6 <= 0.05 and .z != null and (.tier == "P" or .tier == "H" or .tier == "N"))) | {ask_6h_to_60m_pp_on_z: (map({x: .z, e: ((.a60 - .a6) * 100), d}) | ols), ask_60m_to_pre_pp_on_z: (map({x: .z, e: ((.ap - .a60) * 100), d}) | ols), mean_abs_6h_60m_pp: (map((.a60 - .a6)|fabs)|add/length*100|r4), mean_abs_60m_pre_pp: (map((.ap - .a60)|fabs)|add/length*100|r4), calib_85_pre: (map(select(.ap >= 0.85)) | group_by((.mp * 50 | floor)) | map({b: ((.[0].mp * 50 | floor) / 50), n: length, mid: (map(.mp)|add/length|r4), hit: (map(.y)|add/length|r4)})), calib_no85_pre: (map(select((1 - .bp) >= 0.85)) | group_by(((1 - .mp) * 50 | floor)) | map({b: (((1 - .[0].mp) * 50 | floor) / 50), n: length, mid: (map(1 - .mp)|add/length|r4), hit: (map(1 - .y)|add/length|r4)}))}
```

z-band pass (printed only, in report 3.1):
```
map(select(.m6 != null and .wp <= 0.05 and .w6 <= 0.05 and .z != null)) | map(. + {zb: (if .z >= 1 then "z_ge_1" elif .z <= -1 then "z_le_-1" else "mid" end)}) | group_by(.zb) | map({zb: .[0].zb, n: length, mean_z: (map(.z)|add/length|r4), steam_pp: (map(.mp - .m6)|add/length*100|r4), resid_pre_pp: (map(.y - .mp)|add/length*100|r4)}) | .[]
```

## Notes

- The z-band pass did not apply the tier P/H/N filter, but its bands sum to 21,729, exactly the tight panel, so U0/U1 rows carry null z and the filter is redundant.
- `y` in `k_path_2026.jsonl` is the YES outcome; NO-ceiling hit = 1 - y.
- No Dec 27+ data exists for MLB; nothing sealed was touched.
