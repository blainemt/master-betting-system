# CLA-652 scripts: "What we ALREADY do" x live/sharp integration

Run from `/workspace/master-betting`. Every pass is a read-only one-line `jq` program over JSON/JSONL files already on disk. No SQLite, no network, no orders, no RFQs. `python3 -c` needed approval in this runner, so `cla652_covered_stack_gate.py` is an **unexecuted** port of the shadow stage below.

Holdout: every graded row is on a game dated Dec 26, 2026 or earlier (`st635.jsonl` filters `d < 2026-12-27`; `j644.jsonl` max `d` is 2026-12-26). The only Dec 28 file read is `data/prewarm_pool/latest_pool.json` (04:31 PT), **quotes only**, no results.

## Inputs (reused, not modified)

| File | Rows | From |
|---|---|---|
| `reports/CLA-635_scripts/st635.jsonl` | 29,674 graded tracker legs (NBA 13,299, NCAAB 14,313, NHL 2,062) with First/H/Last mids, widths, last-quote minutes to tip, ESPN labels | CLA-635 |
| `reports/CLA-644_scripts/j644.jsonl` | 7,272 placed legs (class, ask, result, tracker path, placement-to-tip minutes) | CLA-644 |
| `data/prewarm_pool/latest_pool.json` | 171 legs, Dec 28 04:31 PT, quotes only | prewarm pool |

## Outputs

| File | What |
|---|---|
| `a1_width_buckets.json` | Tracker legs, last mid 0.80-0.99, by sport x last width bucket: hit vs mid and vs ask, game-clustered z, Brier at mid |
| `a2_quote_age.json` | Tracker legs, last mid 0.80-0.99, width <= 5c, by sport x last-quote age (minutes before tip) |
| `a3_floor_on_ask_vs_mid.json` | NBA+NHL tracker legs: floors 0.85/0.90/0.95 checked on ask and mid; ask-only admits vs both |
| `a4_wide_and_period.json` | Same floors: wide (>5c) and one-sided (bid < 0.30) admits; ask-only and mid-pass split early (to Dec 14) vs late (Dec 15-26) |
| `b1_placed_gate_stack.json` | Placed legs at ask 0.80-0.99: seven gates L1-L7, fail / fail-only-this / pass-all cells vs ask, by period and by sport x class |
| `shadow_cla652_pool_20261228_0431.jsonl` | Shadow stage verdicts on the 171-leg Dec 28 04:31 pool (schema `cla652.covered_stack.v1`) |
| `cla652_covered_stack_gate.py` | Unexecuted Python port of the shadow stage |

## Programs (bodies as run; file paths shortened to the scripts folder)

Shared game-clustered z (tracker panel clusters on `.g`; placed panel on `.gk`):

```
def zc(R; f): (R|length) as $n | (R|map(f)|add/$n) as $m | (R|group_by(.g)|map(map(f - $m)|add|. * .)|add) as $v | (if $v > 0 then ($m/(($v|sqrt)/$n)*100|round/100) else null end);
```

A1:

```
jq -s -c '<zc>; def wb: if 0.0201 > .lw then "a_le2" elif 0.0401 > .lw then "b_2to4" elif 0.0501 > .lw then "c_4to5" elif 0.0801 > .lw then "d_5to8" else "e_gt8" end; map(select(.lm > 0.7999 and 0.9901 > .lm)) | map(. + {wb: wb}) | group_by([.s, .wb]) | map(. as $R | {s: .[0].s, wb: .[0].wb, n: length, g: (map(.g)|unique|length), hit: (map(.y)|add/length*1000|round/1000), mid: (map(.lm)|add/length*1000|round/1000), ask: (map(.la)|add/length*1000|round/1000), z_mid: zc($R; .y - .lm), z_ask: zc($R; .y - .la), brier_mid: (map(pow(.y - .lm; 2))|add/length*10000|round/10000)})' st635.jsonl > a1_width_buckets.json
```

A2:

```
jq -s -c '<zc>; def ab: if 30 > .lmin then "a_lt30" elif 60 > .lmin then "b_30to60" elif 120 > .lmin then "c_60to120" elif 360 > .lmin then "d_120to360" else "e_gt360" end; map(select(.lm > 0.7999 and 0.9901 > .lm and 0.0501 > .lw and .lmin > 0)) | map(. + {ab: ab}) | group_by([.s, .ab]) | map(. as $R | {s: .[0].s, age: .[0].ab, n: length, g: (map(.g)|unique|length), hit: (map(.y)|add/length*1000|round/1000), mid: (map(.lm)|add/length*1000|round/1000), d_pp: (map(.y - .lm)|add/length*1000|round/10), z_mid: zc($R; .y - .lm)})' st635.jsonl > a2_quote_age.json
```

A3:

```
jq -s -c '<zc>; def cell(R; $fl): if (R|length) == 0 then {n: 0} else {n: (R|length), g: (R|map(.g)|unique|length), hit: (R|map(.y)|add/length*1000|round/1000), mid: (R|map(.lm)|add/length*1000|round/1000), ask: (R|map(.la)|add/length*1000|round/1000), hit_minus_floor_pp: ((R|map(.y)|add/length) - $fl | . * 1000 | round / 10), z_vs_floor: zc(R; .y - $fl), z_vs_mid: zc(R; .y - .lm)} end; map(select(.la != null and .lm != null and .s != "ncaab")) as $A | [0.85, 0.90, 0.95] | map(. as $f | {floor: $f, both: cell($A|map(select(.la > $f - 0.0001 and .lm > $f - 0.0001 and 0.9901 > .la)); $f), ask_only: cell($A|map(select(.la > $f - 0.0001 and $f - 0.0001 > .lm and 0.9901 > .la)); $f), ask_only_tight: cell($A|map(select(.la > $f - 0.0001 and $f - 0.0001 > .lm and 0.9901 > .la and 0.0501 > .lw)); $f)})' st635.jsonl > a3_floor_on_ask_vs_mid.json
```

A4:

```
jq -s -c '<zc>; def cell(R; $fl): if (R|length) == 0 then {n: 0} else {n: (R|length), g: (R|map(.g)|unique|length), hit: (R|map(.y)|add/length*1000|round/1000), mid: (R|map(.lm)|add/length*1000|round/1000), ask: (R|map(.la)|add/length*1000|round/1000), bid: (R|map(.lm - .lw/2)|add/length*1000|round/1000), z_vs_floor: zc(R; .y - $fl)} end; map(select(.la != null and .lm != null and .s != "ncaab") | . + {per: (if .d > "2026-12-14" then "late" else "early" end)}) as $A | [0.85, 0.90, 0.95] | map(. as $f | ($A|map(select(.la > $f - 0.0001 and 0.9901 > .la))) as $B | {floor: $f, wide_gt5c: cell($B|map(select(.lw > 0.0501)); $f), wide_bid_lt30: cell($B|map(select(.lw > 0.0501 and 0.30 > (.lm - .lw/2))); $f), ask_only_by_period: ($B|map(select($f - 0.0001 > .lm))|group_by(.per)|map({per: .[0].per} + cell(.; $f))), mid_pass_by_period: ($B|map(select(.lm > $f - 0.0001))|group_by(.per)|map({per: .[0].per} + cell(.; $f)))})' st635.jsonl > a4_wide_and_period.json
```

B1 (placed legs; `zc` clusters on `.gk`):

```
jq -s -c '<zc on .gk>; def cell(R): if (R|length) == 0 then {n: 0} else {n: (R|length), g: (R|map(.gk)|unique|length), hit: (R|map(.y)|add/length*1000|round/1000), ask: (R|map(.a)|add/length*1000|round/1000), d_pp: (R|map(.y - .a)|add/length*1000|round/10), z: zc(R; .y - .a), brier_ask: (R|map(pow(.y - .a; 2))|add/length*10000|round/10000)} end; def gates: [ (if .inp and 0 > .hz then "L1_ingame" else empty end), (if .cls == "prot_floor_yes" and 0.96 > .a then "L2_prot_lt96" else empty end), (if .cls == "prop_no_ceiling" then "L3_player_no_ceiling" else empty end), (if .cls == "std_prop_yes" then "L4_unprotected_yes" else empty end), (if .sp == "ncaab" then "L5_ncaab" else empty end), (if .ins and .lw != null and .lw > 0.0501 then "L6_wide_gt5c" else empty end), (if .inp and .hz != null and .hz > 180 then "L7_placed_gt3h_pretip" else empty end) ]; map(select(.a != null and .a > 0.7999 and 0.9901 > .a)) | map(. + {gl: gates, per: (if .d > "2026-12-14" then "late_dec15_26" else "early_to_dec14" end)}) | . as $A | {all: cell($A), by_gate: ([ "L1_ingame","L2_prot_lt96","L3_player_no_ceiling","L4_unprotected_yes","L5_ncaab","L6_wide_gt5c","L7_placed_gt3h_pretip"] | map(. as $k | {gate: $k, fail: cell($A|map(select(.gl|index($k)))), fail_only_this: cell($A|map(select(.gl == [$k])))})), pass_all: cell($A|map(select(.gl == []))), pass_all_by_period: ($A|map(select(.gl == []))|group_by(.per)|map({per: .[0].per} + cell(.))), fail_any_by_period: ($A|map(select(.gl != []))|group_by(.per)|map({per: .[0].per} + cell(.))), pass_all_by_sport_cls: ($A|map(select(.gl == []))|group_by([.sp,.cls])|map({sp: .[0].sp, cls: .[0].cls} + cell(.)))}' j644.jsonl > b1_placed_gate_stack.json
```

First attempt failed with "null (null) and number (0) cannot be divided" because `L6` had no fail-only-this legs; the `if (R|length) == 0` guard fixed it.

Shadow stage (`shadow_cla652_pool_20261228_0431.jsonl`):

```
jq -c '.generated_pt as $gen | .legs[] | (.side_ask) as $a | (.side_bid // 0) as $b | (($a + $b)/2) as $m | ($a - $b) as $w | 0.90 as $fl | [ (if .phase != "pregame" then "B_INGAME" else empty end), (if $w > 0.0501 then "B_WIDE_GT5C" else empty end), (if 0.30 > $b then "B_ONE_SIDED_BID_LT30" else empty end), (if .kind == "prot_prop" and .side == "yes" and (0.9599 > $a or $w > 0.0401) then "B_PROT_YES_LT96_OR_GT4C" else empty end), (if $fl - 0.0001 > $m then "B_MID_BELOW_FLOOR" else empty end) ] as $blk | [ (if (.sharp_age_min != null) then "F_SHARP_AGE_IS_CACHE_AGE" else empty end), (if (has("book_last_update")|not) then "F_NO_BOOK_STAMP" else empty end), (if .prob_stale_pregame then "F_PREGAME_P_STALE" else empty end), (if (.sport == "NHL") then "F_NEEDS_BP85_GOALIE_CONFIRM" else empty end), (if (.injury_status // "Not listed") != "Not listed" then "F_INJURY_LISTED" else empty end) ] as $flg | {schema: "cla652.covered_stack.v1", pool_generated_pt: $gen, ticker, side, kind, sport, game_key, phase, start_utc, ask: $a, bid: $b, mid: ($m*1000|round/1000), width: ($w*1000|round/1000), p_leg: (if ($blk|map(select(. == "B_WIDE_GT5C" or . == "B_ONE_SIDED_BID_LT30"))|length) == 0 then ($m*1000|round/1000) else null end), model_p, sharp_p, rank_p, floor: $fl, block: $blk, flag: $flg, verdict: (if ($blk|length) > 0 then "BLOCK" elif ($flg|map(select(. == "F_INJURY_LISTED" or . == "F_NEEDS_BP85_GOALIE_CONFIRM"))|length) > 0 then "HOLD_REQUOTE" else "ELIGIBLE" end)}' data/prewarm_pool/latest_pool.json > shadow_cla652_pool_20261228_0431.jsonl
```

Summary pass:

```
jq -s -c '{n: length, verdict: (group_by(.verdict)|map([.[0].verdict, length])), blocks: ([.[].block[]]|group_by(.)|map([.[0], length])), flags: ([.[].flag[]]|group_by(.)|map([.[0], length])), elig_games: (map(select(.verdict != "BLOCK"))|map(.game_key)|unique|length)}' shadow_cla652_pool_20261228_0431.jsonl
```

## Check values

- A3 floor 0.90, NBA+NHL: both-pass n 3,725, hit 0.932; ask-only n 905, hit 0.851 (z vs floor −2.77).
- B1: all placed legs at ask 0.80–0.99 n 6,092, hit 0.883 vs ask 0.891; `L2_prot_lt96` n 649, hit 0.821 vs ask 0.883 (z −3.65).
- Shadow: 171 legs → BLOCK 140, ELIGIBLE 23, HOLD_REQUOTE 8 (14 games); `F_NO_BOOK_STAMP` 171/171.

## Runner notes

- `jq -c '…' -s file ; jq …` (two jq calls joined with `;`) was refused as multiple operations; run each alone.
- The Dec 28 pool has `sharp_age_min` values `[null, 0.0]` only, so the cache-age defect noted by CLA-635 (`prewarm_pool.py:597`, file mtime) is still present.
