# CLA-374 scripts

These files support `../cla-374_leg_selection_rules_not_found.md`. This is research and shadow work only. No database, network call, RFQ or order was used, and no production file was touched.

Every number here comes from inline `jq` run on 2026-12-27 between 8:35 and 8:50 PM PT. The runner refused `python3`.

## Inputs (read-only)

- `research/claude_architect/reports/CLA-276_scripts/ledger.jsonl`. This holds 34,674 graded legs: 8,021 placed legs (`src` = `plc`, scored at the ask, 46 dates from Oct 21 to Dec 26) and 26,653 tracked legs (`src` = `trk`, scored at the mid, with the ask in `a`, 21 dates from Dec 3 to Dec 26). No row is from Dec 27 or later.
- `data/prewarm_pool/latest_pool.json` (generated 2026-12-27 at 20:29:38 PT). This is prices only; no results were opened. It is used only for the worked examples.

## Outputs

| File | Pass | Content |
|---|---|---|
| `a_band_table.jsonl` | A | Hit rate, mean price, gap, date-clustered SE and Brier score by source, protected class and band, plus the early/late split (before or after Dec 16) |
| `b_dependence.json` | B | Pooled within-game residual correlation, with expected and observed games that had 2+ misses, by sport and by line versus prop; also the cross-game same-date correlation |
| `c_wf_floor.jsonl` | C | Walk-forward learned class price floor (rule R2) against the static rule (rule R1), one row per test leg |
| `d_pool_dec28.jsonl` | D | Slim extract of the 46 pool legs |
| `d_pool_rules.json` | D | Vetoes and kept legs after the leg rules |
| `e_waste_by_band.jsonl` | E | Multiplier waste by band (placed legs at the ask, tracked legs at the mid), with a one-SE range |
| `f_worked_examples.json` | F | Waste ordering of the kept legs, a greedy build and a 16-leg pick |
| `g_waste_wf_trk.jsonl` | G | Tracked legs scored at the ask: waste, gap, SE and Brier score (ask and mid) by band and half |

## Definitions

- `p` is the price the leg is scored at: the ask for placed legs, the mid for tracked legs. `y` is 1 if the leg hit and 0 if it missed.
- A **band** is the price in cents, rounded: 80–84, 85–89, 90–94, 95, 96–97, 98+.
- **Multiplier waste** of a leg with ask `a` and true hit probability `q` is `w = ln(a/q) / ln(1/a)`. A ticket of legs with multiplier-weighted mean waste `w̄` has `P(win) = M^-(1+w̄)` and value per $1 at the product of asks `= M^-w̄`.
- **Within-game correlation** is `rho = Σ_g (S_g² − Q_g) / Σ_g (T_g² − U_g)`, where `S` is the sum of residuals `y − p`, `Q` the sum of squared residuals, `T` the sum of `sqrt(p(1−p))` and `U` the sum of `p(1−p)` over the legs of game `g` (only games with 2+ legs).

## Programs (exact bodies as run, from the repository root)

Pass A, band table:
```
jq -s -c 'def band: (.p*100|round) as $c | if $c < 80 then "lt80" elif $c < 85 then "80-84" elif $c < 90 then "85-89" elif $c < 95 then "90-94" elif $c < 96 then "95" elif $c < 98 then "96-97" else "98+" end; def k: (if .c5 == "PROT_YES" then "PROT_YES" else "other" end); def stats: (length) as $n | (map(.y)|add) as $h | (map(.p)|add) as $s | {n: $n, dates: (map(.d)|unique|length), hit: ($h/$n*1000|round/1000), px: ($s/$n*1000|round/1000), gap_pp: (($h-$s)/$n*1000|round/10), se_pp: ((group_by(.d) | map((map(.y - .p)|add) as $r | $r*$r) | add | sqrt)/$n*1000|round/10), brier: (map((.p - .y)*(.p - .y))|add/$n*100000|round/100000)}; map(select(.p != null and .p >= 0.80)) | map(. + {b: band, k: k, half: (if .d < "2026-12-16" then "early" else "late" end)}) | group_by([.src,.k,.b]) | map({src: .[0].src, k: .[0].k, b: .[0].b} + stats + {early: (map(select(.half=="early")) | if length>0 then {n: length, gap_pp: ((map(.y - .p)|add)/length*1000|round/10)} else null end), late: (map(select(.half=="late")) | if length>0 then {n: length, gap_pp: ((map(.y - .p)|add)/length*1000|round/10)} else null end)}) | .[]' research/claude_architect/reports/CLA-276_scripts/ledger.jsonl > research/claude_architect/reports/CLA-374_scripts/a_band_table.jsonl
```

Pass B, dependence (legs priced from 80c up to but not including 98c):
```
jq -s -c 'def rho(gs): (gs | map((map(.y - .p)|add) as $s | (map((.y - .p)*(.y - .p))|add) as $q | (map(.p*(1 - .p)|sqrt)|add) as $t | (map(.p*(1 - .p))|add) as $u | {num: ($s*$s - $q), den: ($t*$t - $u), k: length, p2: (1 - (map(.p)|reduce .[] as $x (1; . * $x)) - (. as $a | [range(0; $a|length) as $i | (1 - $a[$i].p) * ([range(0; $a|length) as $j | select($j != $i) | $a[$j].p] | reduce .[] as $x (1; . * $x))] | add)), m2: (if (map(1 - .y)|add) >= 2 then 1 else 0 end)}) | map(select(.k >= 2)) | {games: length, pairs_w: (map(.den)|add|.*10|round/10), rho: ((map(.num)|add)/(map(.den)|add)*1000|round/1000), exp_2miss: (map(.p2)|add|.*10|round/10), obs_2miss: (map(.m2)|add)}); map(select(.p != null and .p >= 0.80 and .p < 0.98)) | group_by(.src) | map(.[0].src as $src | {src: $src, all_within: rho(group_by([.d,.g])), by_sport: (group_by(.sp) | map({sp: .[0].sp} + rho(group_by([.d,.g])))), line_prop_within: (map(. + {lp: (if (.c5|startswith("LINE")) then "L" else "P" end)}) | group_by(.lp) | map({lp: .[0].lp} + rho(group_by([.d,.g])))), cross_game_same_date: (group_by([.d,.sp]) | map(group_by(.g) | map({s: (map(.y - .p)|add), t: (map(.p*(1 - .p)|sqrt)|add)})) | map({num: ((map(.s)|add) as $S | $S*$S - (map(.s*.s)|add)), den: ((map(.t)|add) as $T | $T*$T - (map(.t*.t)|add))}) | {rho: ((map(.num)|add)/(map(.den)|add)*10000|round/10000)})})' research/claude_architect/reports/CLA-276_scripts/ledger.jsonl > research/claude_architect/reports/CLA-374_scripts/b_dependence.json
```

Pass C, walk-forward class floor (placed legs from 85c up to but not including 98c; floors tried: 85, 88, 90, 92, 94, 96; a floor qualifies with at least 40 prior legs, at least 4 prior dates, and a prior gap of −1 pp or better; the lowest qualifying floor wins):
```
jq -s -c 'map(select(.src=="plc" and .p != null and .ct >= 85 and .ct < 98)) as $L | ($L|map(.d)|unique) as $D | [ $D[] as $d | ($L|map(select(.d < $d))) as $pr | ($L|map(select(.d == $d))) as $te | ($pr | group_by(.cs) | map({key: .[0].cs, value: (. as $g | [85,88,90,92,94,96] | map(. as $f | ($g|map(select(.ct >= $f))) as $s | select(($s|length) >= 40 and ($s|map(.d)|unique|length) >= 4 and (($s|map(.y - .p)|add)/($s|length)) >= -0.01)) | first)}) | from_entries) as $fl | $te[] | .cs as $c | . + {fl: ($fl[$c] // null), seen: ($fl|has($c)), r1: (if .c5 == "PROT_YES" then .ct >= 96 else true end)} | . + {r2: (.fl != null and .ct >= .fl)} ] | .[]' research/claude_architect/reports/CLA-276_scripts/ledger.jsonl > research/claude_architect/reports/CLA-374_scripts/c_wf_floor.jsonl
```
The summary is a `jq -s` over `c_wf_floor.jsonl`, using the same `st` statistics (n, dates, hits, exp, gap_pp, date-clustered se_pp, brier) over the subsets r1_admit, r1_reject, r2_admit, r2_reject, r1_only and r2_only, restricted to `.seen` (the class had a prior history).

Pass D, the leg rules applied to the pool. This keeps legs that are pregame, have width ≤ 5c, are not `*PROT` YES under 96c, have `p_leg = min(mid, best_p)` from 85c up to but not including 98c, and have an independent `best_p`:
```
jq -c '.legs[] | {t: .ticker, s: .side, sp: .sport, ty: .leg_type, g: .game_key, pl: (.player // null), ph: .phase, st: .start_utc, ask: .side_ask, bid: .side_bid, w: .spread, bp: .best_p, ps: .prob_source, mp: .model_p, inj: (.injury_status // null)}' data/prewarm_pool/latest_pool.json > research/claude_architect/reports/CLA-374_scripts/d_pool_dec28.jsonl
jq -s -c 'def r3: .*1000|round/1000; map(. + {mid: ((.ask + .bid)/2), wc: ((.ask - .bid)*100|round)} | . + {pl_: (if .bp != null and .bp < .mid then .bp else .mid end)} | . + {veto: ([ (if .ph != "pregame" then "live" else empty end), (if .wc > 5 then "width" else empty end), (if .ty == "prot_yes_floor" and .ask < 0.96 then "prot_sub96" else empty end), (if .pl_ < 0.85 then "below85" else empty end), (if .pl_ >= 0.98 then "ge98" else empty end), (if .bp == null then "no_indep_p" else empty end) ])}) as $L | {vetoes: ($L | map(select(.veto|length>0)) | map({t, ty, ask, bid, mid: (.mid|r3), bp, veto})), kept: ($L | map(select(.veto|length==0)) | sort_by(-.pl_) | map({t, ty, g, ask, mid: (.mid|r3), bp, p: (.pl_|r3), kap: (.pl_/.ask|r3)})), kept_n: ($L|map(select(.veto|length==0))|length), mult_all_kept: ($L|map(select(.veto|length==0))|map(1/.ask)|reduce .[] as $x (1; . * $x)|.*100|round/100), pwin_all_kept: ($L|map(select(.veto|length==0))|map(.pl_)|reduce .[] as $x (1; . * $x)|.*10000|round/10000), exp_miss: ($L|map(select(.veto|length==0))|map(1 - .pl_)|add|r3)}' research/claude_architect/reports/CLA-374_scripts/d_pool_dec28.jsonl > research/claude_architect/reports/CLA-374_scripts/d_pool_rules.json
```

Pass E/G, waste by band. Pass G scores tracked legs at the ask:
```
jq -s -c 'map(select(.src=="trk" and .a != null and .a >= 0.80 and .a < 1)) | map(. + {ca: (.a*100|round), half: (if .d < "2026-12-16" then "early" else "late" end)} | . + {b: (if .ca < 85 then "80-84" elif .ca < 90 then "85-89" elif .ca < 95 then "90-94" elif .ca < 96 then "95" elif .ca < 98 then "96-97" else "98+" end)}) | group_by([.b,.half]) | map((length) as $n | (map(.y)|add/$n) as $h | (map(.a)|add/$n) as $px | {b: .[0].b, half: .[0].half, n: $n, dates: (map(.d)|unique|length), gap_vs_ask_pp: (($h - $px)*1000|round/10), se_pp: ((group_by(.d) | map((map(.y - .a)|add) as $r | $r*$r) | add | sqrt)/$n*1000|round/10), waste: ((($px/$h)|log)/((1/$px)|log)*100|round/100), brier_ask: (map((.a - .y)*(.a - .y))|add/$n*100000|round/100000), brier_mid: (map((.m - .y)*(.m - .y))|add/$n*100000|round/100000)}) | .[]' research/claude_architect/reports/CLA-276_scripts/ledger.jsonl > research/claude_architect/reports/CLA-374_scripts/g_waste_wf_trk.jsonl
```

Pass F, the builder variants. A leg is added in ascending waste order if its game holds fewer than `$cap` legs, the game's expected misses stay at or under `$mm`, and the leg's waste is at or under `$wmax`:
```
jq -c '.kept | map(. + {w: (((.ask/.p)|log)/((1/.ask)|log)), pl: (.t|split("-")|.[2])}) | sort_by(.w) as $K | def build($cap; $mm; $wmax): reduce ($K[] | select(.w <= $wmax)) as $l ({legs: [], m: 1, pw: 1, em: 0, gc: {}, gm: {}}; (.gc[$l.g] // 0) as $c | (.gm[$l.g] // 0) as $e | if $c >= $cap or ($e + (1 - $l.p)) > $mm then . else .legs += [$l.t] | .m *= (1/$l.ask) | .pw *= $l.p | .em += (1 - $l.p) | .gc[$l.g] = $c + 1 | .gm[$l.g] = $e + (1 - $l.p) end) | {cap: $cap, mm: $mm, wmax: $wmax, n: (.legs|length), mult: (.m*100|round/100), pwin: (.pw*10000|round/10000), value: (.pw*.m*1000|round/1000), exp_miss: (.em*1000|round/1000), games: (.gc|length)}; [build(99; 99; 99), build(3; 0.20; 99), build(3; 0.20; 0.60), build(3; 0.20; 0.30), build(2; 0.20; 0.60)] | .[]' research/claude_architect/reports/CLA-374_scripts/d_pool_rules.json
```
The `exp_miss` field inside `f_worked_examples.json` → `t100` is a bug in the first version: it repeats `pwin`. Use the variant output above, which the report quotes.

## Traps

- `ledger.jsonl` rows carry no leg id (`leg` is null except for 393 Dec 26 placed rows). Placed rows contain about 1,000 repeats of the same date, game, family, side and cents key, which are either the same leg on several tickets or different players at the same price. Pass B therefore leads with the tracked panel.
- Band "95" holds exactly-95c asks for placed and ask-scored legs. For mid-scored legs it also holds mids of 94.5c and up to just under 95.5c.
- Waste is undefined at a 100% hit rate (the formula gives −1). The placed `*PROT` 96c+ cells are 90 of 90, so their waste is only bounded.
