# CLA-204 scripts and extracts

Everything in the CLA-204 report was computed with single-line `jq` programs pasted inline (Python and DuckDB are refused in the parallel runner). No database and no parquet was read. Paths are relative to the repo root; `R` stands for `research/claude_architect/reports`.

## Files

| File | Rows | Contents |
|---|---|---|
| `alert_wf.jsonl` | 7,228 | `R/CLA-183_scripts/wf.jsonl` rows (tracked Kalshi legs, Dec 8-25, width 5c or less) plus `gap` (cal_p minus mid), `dl` (walk-forward shortfall of alert legs at gap thresholds 0.02 / 0.05 / 0.10, shrunk with 50 pseudo-legs), `ntr` (alert legs in training) and `qa` (mid minus max(dl, 0) on alert legs, else mid) |
| `nfl_wind_wf.jsonl` | 30,360 | 3,795 outdoor NFL games 2006-2026 with recorded wind, eight legs each: `sd` (`no_over` / `yes_over`), `K` (10.5, 14.5, 17.5, 21.5), `w` (1 if wind 15+ mph), `y`, `pp` (pooled table from earlier seasons), `pw` (table split by `w` from earlier seasons), `g`, `s` |
| `cla204_external_claims_shadow.py` | — | Prototype of report section 7. **Never executed.** |

Field names in `wf.jsonl`: `sp` sport, `ty` market, `sd` side, `d` slate date, `g` game id, `a` ask, `m` mid, `c` production `cal_p`, `y` result.

## Program 1: alert walk-forward (report 4.1)

```
jq -s -c 'def clip: if . < 0.01 then 0.01 elif . > 0.99 then 0.99 else . end; [0.02, 0.05, 0.10] as $T | map(select((.a - .m) <= 0.0251)) | group_by(.sp) | map((group_by(.d)) as $D | reduce $D[] as $day ({acc: [{s:0,n:0},{s:0,n:0},{s:0,n:0}], out: []}; .acc as $A | .out += ($day | map(. as $r | ($r.c - $r.m) as $g | $r + {gap: $g, dl: [range(0;3) as $i | ($A[$i].s / ($A[$i].n + 50))], ntr: [range(0;3) as $i | $A[$i].n], qa: [range(0;3) as $i | (if $g >= $T[$i] then (($A[$i].s / ($A[$i].n + 50)) as $dl | ($r.m - (if $dl > 0 then $dl else 0 end)) | clip) else $r.m end)]})) | .acc = [range(0;3) as $i | ($day | map(select((.c - .m) >= $T[$i]))) as $al | {s: ($A[$i].s + ($al | map(.m - .y) | add // 0)), n: ($A[$i].n + ($al | length))}]) | .out) | flatten | .[]' R/CLA-183_scripts/wf.jsonl > R/CLA-204_scripts/alert_wf.jsonl
```

Scoring: Brier of `.m`, `.c`, `min(.c, .m)` and `.qa[0..2]`; paired difference against `.m` with standard error from per-date sums of the difference (centred), divided by the leg count.

Golden values: all 7,228 legs, Brier of mid 0.06856; model +0.00506 (SE 0.00081); alert at 0.10: -0.00006 (0.00019). Alert legs 1,635 / 953 / 370.

## Program 2: top 16 per slate (report 4.2)

```
jq -s -c 'def top(f): sort_by(0 - f) | reduce .[] as $r ({g: {}, out: []}; if (.out | length) < 16 and (.g[$r.g] | not) then .g[$r.g] = true | .out += [$r] else . end) | .out; def st: {n: length, hit: (map(.y) | add), perfect: (if (map(.y) | add) == length then 1 else 0 end), pa: (map(.a | log) | add | exp), pm: (map(.m | log) | add | exp)}; map(select((.a - .m) <= 0.0251)) | group_by(.d) | map(. as $s | {d: $s[0].d, edge_model90: ($s | map(select(.c >= 0.9)) | top(.c - .a) | st), edge_both90: ($s | map(select(.c >= 0.9 and .m >= 0.9)) | top(.c - .a) | st), antiedge_mid90: ($s | map(select(.m >= 0.9)) | top(.a - .c) | st), cal: ($s | top(.c) | st), mid: ($s | top(.m) | st)}) | map(select(.mid.n == 16 and .edge_model90.n == 16 and .edge_both90.n == 16)) | .[]' R/CLA-183_scripts/wf.jsonl
```

Golden values (13 slates, 208 legs per rule): hits 156 / 193 / 194 / 192 / 204; perfect slips 0 / 4 / 1 / 4 / 9. Dollar return on 13 tickets of $10 at the product of asks: $0.00 / $114.63 / (not computed) / $109.60 / $110.96.

## Program 3: NFL wind walk-forward (report 4.5)

```
jq -s -c 'def rt($K): {no: ((map(select(.tr < $K)) | length) / length), yes: ((map(select(.tr > (0 - $K))) | length) / length)}; map(select(.hs != null and .as != null and .tl != null and .wind != null and (.roof == "outdoors" or .roof == "open")) | {g, s, w: (if .wind >= 15 then 1 else 0 end), tr: (.hs + .as - .tl)}) as $R | range(2006; 2027) as $S | ($R | map(select(.s < $S))) as $tr | ([10.5, 14.5, 17.5, 21.5] | map(. as $K | {K: $K, p: ($tr | rt($K)), w: ($tr | map(select(.w == 1)) | rt($K)), c: ($tr | map(select(.w == 0)) | rt($K))})) as $TB | ($R | map(select(.s == $S)))[] | . as $r | $TB[] | . as $t | ({sd: "no_over", y: (if $r.tr < $t.K then 1 else 0 end), pp: $t.p.no, pw: (if $r.w == 1 then $t.w.no else $t.c.no end)}, {sd: "yes_over", y: (if $r.tr > (0 - $t.K) then 1 else 0 end), pp: $t.p.yes, pw: (if $r.w == 1 then $t.w.yes else $t.c.yes end)}) | . + {g: $r.g, s: $r.s, w: $r.w, K: $t.K}' R/CLA-086_scripts/nfl_feat.jsonl > R/CLA-204_scripts/nfl_wind_wf.jsonl
```

Golden values: windy games 466, calm 3,329. NO Over K 17.5: windy 92.27% (pooled table 88.15%), calm 88.83%. YES Over K 17.5: windy 88.84% (pooled 92.01%). Brier, wind table minus pooled, windy NO Over legs: -0.00175 (game-clustered SE 0.00066).

Do not compute the tables per test row (filtering the training set inside the leg loop): that version took over five minutes. Build the 24 rates once per season, as above.

## Other tables (same inputs, simple group-and-average programs)

| Report table | Input | Definition |
|---|---|---|
| 4.1 gap buckets | `wf.jsonl`, width 5c or less | group by sport and `c - m` bucket; `hit - mid` with date-clustered SE |
| 4.1 placed legs | `research/loss_autopsy/legs_all.jsonl` | rows with an ask and a hit/miss result; class `PROT_YES` if `.market` ends with `PROT`, else by side; `unique_by(ticker_side_date)` **then** ask 0.90+; gap = `(cal_p // model_p) - ask`. Filtering ask 0.90+ before `unique_by` gives 254 protected legs instead of 247 |
| 4.2 tickets | `legs_all.jsonl` | group by `combo`, keep tickets whose legs are all hit/miss; `won` = every leg hit (not the `ticket_won` flag) |
| 4.3 bands | `wf.jsonl` | mid bands of 2c; width `a - m` of 0.0101 or less = 2c or tighter |
| 4.4, 4.7 moneylines | `R/CLA-113_scripts/games_{mlb,ncaab,ncaaf,nhl}.jsonl` | favourite = side with close probability `pc` 0.5+; Brier of `po` and `pc` against `hw`; cluster key `fk`. For MLB use all rows: `qm` is a signed quorum-move flag, and filtering on it selects moved games |
| 4.6 home field, keys | `R/CLA-086_scripts/nfl_feat.jsonl` | `sp` is positive when the home team is favoured; residual = `hs - as - sp`; non-neutral games only for the home-field table |
| 4.8 dueness | `R/CLA-193_scripts/nba_lights.jsonl` | width `a - b` of 0.05 or less, mid = `(a + b) / 2`; flags from `h5, n5, h20, n20` |
| 4.9 Dabble | `R/CLA-111_scripts/wf_legs.jsonl` | by `tier`; `pm` model, `q` anchor, `pe` builder probability |

## Traps met in this run

- `placed_lights_dec26.jsonl` has no `cp` column, so a model-gap split on the Dec 26 holdout returns nothing.
- `legs_all.jsonl` tickets have 2 to 150 legs (median 34); `ticket_won` is true for 4 of 177 fully graded tickets while only 1 has every leg hit.
- nflverse wind is recorded for 44 of 161 outdoor games in 2026, none of them at 15+ mph.
