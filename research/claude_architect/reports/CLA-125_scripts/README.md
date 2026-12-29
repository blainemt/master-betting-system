# CLA-125 scripts and reproduction

Everything in the report was computed with inline `jq` (the runner refuses Python and DuckDB).
Each program below is one line; run it from the repo root. `R` stands for
`research/claude_architect/reports`.

No new extract files were written: all inputs are extracts saved by earlier briefs.

| Input | Rows | Built by |
|---|---:|---|
| `R/CLA-053_scripts/nba_panel_box.jsonl` | 13,215 | CLA-053: real Kalshi NBA legs, last pre-tip quote, `bid`, `ask`, `mp` (raw model), `cp` (production calibrated), `hit`, prior-20-game fields `n20`, `R20`, forecast `mean`, `sd`, `pm`, realized `av`, `am`, `mar`, pregame spread `bs` |
| `R/CLA-053_scripts/box_rows.jsonl` | 7,606 | CLA-053: 2026-27 NBA player box rows |
| `R/CLA-090_scripts/legs_fl.jsonl` | 25,712 | CLA-090: first and last quote per tracked leg (`la` last ask, `lm` last mid), all sports |
| `R/CLA-103_scripts/panel_trk.jsonl` | 25,712 | CLA-103: tracked legs with ask `a`, mid `m`, production probability `c`, result `y` |
| `R/CLA-114_scripts/avail_h.jsonl` | 4,913 | CLA-114: rotation player-games with status class at 360/180/90/60/30 minutes before tip (`h`), `sit`, `gap` |
| `research/loss_autopsy/legs_all.jsonl` | 8,440 | placed ticket-legs; `spread` is recorded on 2,132 rows |

## Shared helper

Date-clustered (CR1) mean and standard error of a per-row quantity, in points:

```
def cl(f): group_by(.dt) | (map(length) | add) as $N | ((map(map(f) | add) | add) / $N) as $m | length as $G | {n: $N, G: $G, mean: ($m * 1000 | round / 10), se: (if $G < 2 then null else (((map(((map(f) | add) - $m * length) | . * .) | add) * $G / ($G - 1) | sqrt) / $N * 1000 | round / 10) end)};
```

Every program below starts with this definition (it is omitted from the listings to keep them readable;
paste it in front). Keep each program on one line and free of apostrophes.

## P1. Width table (report 4.1)

```
jq -s -c '<cl> map(. + {w: ((.ask - .bid) * 100 | round)}) | map(. + {wb: (if .w <= 1 then "1c" elif .w == 2 then "2c" elif .w <= 4 then "3-4c" elif .w <= 7 then "5-7c" else "8c+" end), ab: (if .ask < 0.85 then "1:<85" else "2:85+" end), mid: ((.ask + .bid) / 2)}) | group_by([.ab, .wb]) | map({ab: .[0].ab, wb: .[0].wb, hit: ((map(.hit) | add) / length * 1000 | round / 10), ask: ((map(.ask) | add) / length * 1000 | round / 10), mid: ((map(.mid) | add) / length * 1000 | round / 10), res_ask: cl(.hit - .ask), res_mid: (cl(.hit - .mid) | {mean, se}), brier_mid: ((map((.hit - .mid) | . * .) | add) / length), brier_ask: ((map((.hit - .ask) | . * .) | add) / length), brier_cp: ((map((.hit - .cp) | . * .) | add) / length)}) | .[]' R/CLA-053_scripts/nba_panel_box.jsonl
```

The side-by-half table uses the same input with `select(.ask >= 0.85)`, `wb` = `w8+` / `w5-7` / `w<5`,
`half` = `H1` if `.dt <= "2026-12-14"`, grouped by `[.wb, .side, .half]`, reporting means of `hit`, `ask`,
`bid`, mid, `cp`, `mp`.

## P2. Walk-forward anchor (report 4.2)

```
jq -s -c '<cl with means scaled by 100000 instead of 1000/10> def sq: . * .; map(. + {w: (.ask - .bid)}) | . as $R | ($R | map(.dt) | unique) as $D | [range(5; ($D | length))] | map($D[.] as $d | ($R | map(select(.dt < $d))) as $tr | ([0, 0.25, 0.5, 0.75, 1] | map(. as $th | {th: $th, b: (($tr | map((.hit - (.ask - $th * .w)) | sq) | add) / ($tr | length))}) | min_by(.b) | .th) as $th | $R | map(select(.dt == $d)) | map({dt, w, a85: (.ask >= 0.85), th: $th, e_cp: ((.hit - .cp) | sq), e_ask: ((.hit - .ask) | sq), e_mid: ((.hit - (.ask + .bid) / 2) | sq), e_wf: ((.hit - (.ask - $th * .w)) | sq), e_mp: ((.hit - .mp) | sq)})) | flatten | {test_n: length, th_path: (group_by(.dt) | map(.[0].th)), brier: {cp: ((map(.e_cp) | add) / length), ask: ((map(.e_ask) | add) / length), mid: ((map(.e_mid) | add) / length), wf: ((map(.e_wf) | add) / length), mp: ((map(.e_mp) | add) / length)}, d_wf_cp: cl(.e_wf - .e_cp), d_mid_cp: cl(.e_mid - .e_cp), d_mid_ask: cl(.e_mid - .e_ask)}' R/CLA-053_scripts/nba_panel_box.jsonl
```

The first five dates are training only. The subset rows in the report add
`map(select(.a85 and .w >= 0.045))` and `map(select(.a85 and .w < 0.045))`.

## P3. Other sports (report 4.3)

Ask against mid by sport and inferred width:

```
jq -s -c '<cl> map(select(.la != null and .lm != null and .hit != null and .la >= 0.85 and .la < 1)) | map(. + {dt: .tip[0:10], w: ((.la - .lm) * 200 | round)}) | map(. + {wb: (if .w <= 2 then "a:1-2c" elif .w <= 4 then "b:3-4c" elif .w <= 7 then "c:5-7c" else "d:8c+" end)}) | group_by([.s, .wb]) | map({s: .[0].s, wb: .[0].wb, hit: ((map(.hit) | add) / length * 1000 | round / 10), ask: ((map(.la) | add) / length * 1000 | round / 10), mid: ((map(.lm) | add) / length * 1000 | round / 10), res_ask: cl(.hit - .la), res_mid: (cl(.hit - .lm) | {mean, se})}) | .[]' R/CLA-090_scripts/legs_fl.jsonl
```

Production probability against mid (cluster key is `.d` in this file):

```
jq -s -c '<cl grouped by .d> def sq: . * .; map(select(.a != null and .m != null and .c != null and .y != null and .a >= 0.85 and .a < 1)) | map(. + {w: ((.a - .m) * 200 | round)}) | map(. + {wb: (if .w <= 2 then "a:1-2c" elif .w <= 4 then "b:3-4c" else "c:5c+" end)}) | group_by([.sp, .wb]) | map({sp: .[0].sp, wb: .[0].wb, n: length, hit: ((map(.y) | add) / length), mid: ((map(.m) | add) / length), prod_p: ((map(.c) | add) / length), brier_prod: ((map((.y - .c) | sq) | add) / length), brier_mid: ((map((.y - .m) | sq) | add) / length), d_mid_prod: cl(((.y - .m) | sq) - ((.y - .c) | sq))}) | .[]' R/CLA-103_scripts/panel_trk.jsonl
```

## P4. Placed legs (report 4.4)

```
jq -s -c '<cl> map(select(.spread != null and (.result == "hit" or .result == "miss") and .ask != null and .ask > 0)) | unique_by([.ticker, .side, .slate_date]) | map(. + {dt: .slate_date, hit: (if .result == "hit" then 1 else 0 end), w: (.spread * 100 | round), prot: (.market | test("PROT"))}) | map(. + {wb: (if .w <= 2 then "a:1-2c" elif .w <= 4 then "b:3-4c" else "c:5c+" end)}) | group_by([.prot, .wb]) | map({prot: .[0].prot, wb: .[0].wb, hit: ((map(.hit) | add) / length * 1000 | round / 10), ask: ((map(.ask) | add) / length * 1000 | round / 10), mid_implied: ((map(.ask - .spread / 2) | add) / length * 1000 | round / 10), res_ask: cl(.hit - .ask), res_mid: (cl(.hit - (.ask - .spread / 2)) | {mean, se})}) | .[]' research/loss_autopsy/legs_all.jsonl
```

The four-bucket table drops the `prot` key and splits `5-7c` from `8c+`. The profile of the 106 wide legs
selects `.spread >= 0.045` and counts by `slate_date`, `side`, `market` and `lead_h < 0`.

Ticket view:

```
jq -s -c 'map(select(.slate_date >= "2026-12-17" and .slate_date <= "2026-12-23")) | group_by(.combo) | map({n: length, rec: (map(select(.spread != null)) | length), wide: (map(select(.spread != null and .spread >= 0.045)) | length), miss_wide: (map(select(.spread != null and .spread >= 0.045 and .result == "miss")) | length), miss_all: (map(select(.result == "miss")) | length)}) | map(select(.rec > 0)) | {tickets: length, with_wide: (map(select(.wide > 0)) | {n: length, legs: (map(.n) | add), wide_legs: (map(.wide) | add), miss_from_wide: (map(.miss_wide) | add), miss_total: (map(.miss_all) | add), dead_by_wide_only: (map(select(.miss_all > 0 and .miss_all == .miss_wide)) | length)})}' research/loss_autopsy/legs_all.jsonl
```

When the cap entered the gate:

```
git log --format="%h %ad %s" --date=format:"%Y-%m-%d %H:%M" -S "OOS_MAX_SPREAD" -- research/live_snipe/preplacement_gate.py
```

## P5. Last-20 hit share on real legs (report 4.5)

```
jq -s -c '<cl> map(select(.n20 >= 15)) | map(. + {s: (if .side == "yes" then .R20 / .n20 else (.n20 - .R20) / .n20 end)}) | map(. + {sb: (if .s < 0.75 then "a<75" elif .s < 0.85 then "b75-85" elif .s < 0.95 then "c85-95" elif .s < 1 then "d95-99" else "e100" end), ab: (if .ask < 0.70 then "0<70" elif .ask < 0.85 then "1:70-85" elif .ask < 0.93 then "2:85-93" else "3:93+" end)}) | group_by([.side, .ab, .sb]) | map({side: .[0].side, ab: .[0].ab, sb: .[0].sb, hit: ((map(.hit) | add) / length * 1000 | round / 10), ask: ((map(.ask) | add) / length * 1000 | round / 10), res_ask: cl(.hit - .ask), res_mid: (cl(.hit - (.ask + .bid) / 2) | {mean, se})}) | .[]' R/CLA-053_scripts/nba_panel_box.jsonl
```

Base-rate replication on box rows (fixed rung ladders, 20 prior games required):

```
jq -s -c 'def rungs: {pts: [5, 10, 15, 20, 25, 30], reb: [2, 4, 6, 8, 10, 12], ast: [2, 4, 6, 8, 10], tpm: [1, 2, 3, 4, 5]}; group_by(.k) | map(sort_by(.dte)) | map(. as $gs | [range(20; ($gs | length))] | map(. as $i | $gs[$i] as $cur | ($gs[($i - 20):$i]) as $prev | (rungs | to_entries | map(.key as $st | .value | map(. as $N | {st: $st, N: $N, k: ($prev | map(select(.[$st] >= $N)) | length), y: (if $cur[$st] >= $N then 1 else 0 end)})) | flatten)) | flatten) | flatten | {rows: length, tab: (group_by(.k) | map({k: .[0].k, n: length, hit: ((map(.y) | add) / length * 1000 | round / 10)}) | map(select(.k >= 14)))}' R/CLA-053_scripts/box_rows.jsonl
```

## P6. Day-to-day count per game (report 4.6)

```
cat R/CLA-114_scripts/avail_h.jsonl R/CLA-053_scripts/nba_panel_box.jsonl | jq -s -c '<cl> (map(select(has("h"))) | group_by(.g) | reduce .[] as $grp ({}; .[$grp[0].g] = {dtd: ($grp | map(select(.h[2] == "DTD")) | length), cov: ($grp | map(select(.h[2] != null)) | length)})) as $G | map(select(has("ticker"))) | map(select($G[.gid] != null and $G[.gid].cov > 0)) | map(. + {q: $G[.gid].dtd}) | map(. + {qb: (if .q == 0 then "q0" elif .q == 1 then "q1" else "q2+" end)}) | group_by([.side, .qb]) | map({side: .[0].side, qb: .[0].qb, games: (map(.gid) | unique | length), hit: ((map(.hit) | add) / length * 1000 | round / 10), ask: ((map(.ask) | add) / length * 1000 | round / 10), res_ask: cl(.hit - .ask), res_mid: (cl(.hit - (.ask + .bid) / 2) | {mean, se}), brier_mid: ((map((.hit - (.ask + .bid) / 2) | . * .) | add) / length)}) | .[]'
```

`h[2]` is the status class 90 minutes before tip.

## P7. Projection benchmarks (report 4.7)

One row per player-game and market: `unique_by([.gid, .player, .market])` after
`select(.av != null and .mean != null and .sd != null and .sd > 0)`; `e = av - mean`, `zz = e / sd`.
Reported: share with `|e| <= 5` and `|e| > 10` for points with `17 <= mean < 23`; per market the root mean
square of `zz`, shares with `|zz| <= 1`, `|zz| <= 1.645`, `zz < -1.645`, `zz > 1.645`.

Minutes: `unique_by([.gid, .player])` after `select(.am != null and .pm != null and .pm > 0 and .am > 0 and
.mar != null and .mmean != null)`; mean of `|am - pm|`, `am - pm`, `|am - mmean|`; starters are `pm >= 28`,
grouped by `|mar|` (0–5, 6–19, 20+) and by `|bs|` (<5, 5–9.5, 10+).

True-minutes points miss: mean of `|av - mean|` against mean of `|av - mean * am / pm|` on points rows.

## P8. Cushion (report 4.8)

```
jq -s -c '<cl> map(select(.side == "yes" and .ask >= 0.85 and (.ask - .bid) < 0.045 and .mean != null and .sd != null and .sd > 0)) | map(. + {cu: ((.mean - (.thr - 0.5)) / .sd)}) | map(. + {zb: (if .cu < 1 then "a:<1.0" elif .cu < 1.5 then "b:1.0-1.5" elif .cu < 2 then "c:1.5-2.0" else "d:2.0+" end)}) | group_by(.zb) | map({zb: .[0].zb, hit: ((map(.hit) | add) / length * 1000 | round / 10), ask: ((map(.ask) | add) / length * 1000 | round / 10), raw_model: ((map(.mp) | add) / length * 1000 | round / 10), res_ask: cl(.hit - .ask), res_model: (cl(.hit - .mp) | {mean, se})}) | .[]' R/CLA-053_scripts/nba_panel_box.jsonl
```

## P9. Sit rate after a return (report 4.9)

```
jq -s -c 'group_by(.id) | map(sort_by(.ts)) | map(. as $g | [range(1; ($g | length))] | map(. as $i | $g[$i] as $cur | ($g[([0, $i - 3] | max):$i]) as $prev | {sit: $cur.sit, d: ($cur.ts | strftime("%Y-%m-%d")), prev_played: ($g[$i - 1].sit == 0), recent_return: ($prev | map(select(.sit == 0 and .gap >= 3)) | length > 0), h90: $cur.h[2]})) | flatten | map(select(.prev_played)) | group_by(.recent_return) | map({recent_return: .[0].recent_return, n: length, sits: (map(.sit) | add), sit_rate: ((map(.sit) | add) / length * 1000 | round / 10), dates: (map(.d) | unique | length), sit_shown_NL_at_90: (map(select(.sit == 1 and .h90 == "NL")) | length)})' R/CLA-114_scripts/avail_h.jsonl
```

## Ledger counts (report 2.2–2.4)

Status per ledger: `jq -s 'group_by(.test_status) | map({s: .[0].test_status, n: length})' <ledger>`.
Rows holding the stock phrase instead of a claim:

```
jq -s -c '{n: length, boiler: (map(select(.claim_paraphrase | test("coaching/rotation/motivation claim relevant"))) | length)}' research/discovery/podcast_alpha/freebuff_extracts/fbq702_podcast_standings_incentives_motivation_extraction.jsonl
```

## P10. NHL opponent penalty kill (report 4.10)

Input `R/CLA-120_scripts/kl.jsonl` (2,136 rows). Field trap: `w` is the win flag (1 if the leg's side
won), not the width; width is `ask - bid`. `d` is the date, `pp1` first-unit status, `opk` the opponent's
as-of penalty-kill xG against per 60, `oxa` its even-strength xG against per game. The `cl` helper here
groups by `.d`.

```
jq -s -c '<cl grouped by .d> map(select(.j and (.ask - .bid) < 0.045)) | map(. + {mid: ((.ask + .bid) / 2)}) | map(. + {ov: (if .side == "yes" then .w else 1 - .w end), pov: (if .side == "yes" then .mid else 1 - .mid end)}) | map(. + {r: (.ov - .pov), tc: (if .opk < 6.56 then "1tight" elif .opk < 6.96 then "2mid" else "3leaky" end), blk: (if .d <= "2026-12-13" then "A" else "B" end)}) | {n: length, no: (map(select(.side == "no")) | length), pooled: (group_by([.pp1, .tc]) | map({pp1: .[0].pp1, tc: .[0].tc, r: cl(.r)})), blocks: (map(select(.pp1)) | group_by([.blk, .tc]) | map({blk: .[0].blk, tc: .[0].tc, r: cl(.r)}))}' R/CLA-120_scripts/kl.jsonl
```

The even-strength tier check adds `select(.pp1)` and
`ev: (if .oxa < 2.0975 then "1ev_tight" elif .oxa < 2.2126 then "2ev_mid" else "3ev_leaky" end)`, grouped
by `[.ev, .tc]`.

## P11. NFL depth of target (report 4.11)

Input `R/CLA-118_scripts/j.jsonl` (row 1 is league constants, `kind: "lg"`). `y[j]` is the hit flag and
`p2[j]` the walk-forward probability for rung `j`; `z.adot` is the player's prior depth of target. The
`cl` helper here groups by `.wk`.

```
jq -s -c '<cl grouped by .wk> map(select(.kind == null and .z.adot != null)) | map(. as $r | range(0; 7) as $j | select($r.p2[$j] != null and $r.y[$j] != null and $r.p2[$j] >= 0.80) | {mk: $r.mk, k: $r.k, wk: ($r.s * 100 + $r.w), e: ($r.y[$j] - $r.p2[$j]), tc: (if $r.k == "WR" then (if $r.z.adot < 9.6 then "1short" elif $r.z.adot < 12.2 then "2mid" else "3deep" end) else (if $r.z.adot < 5.8 then "1short" elif $r.z.adot < 7.4 then "2mid" else "3deep" end) end)}) | group_by([.mk, .k, .tc]) | map({mk: .[0].mk, k: .[0].k, tc: .[0].tc, r: cl(.e)}) | .[]' R/CLA-118_scripts/j.jsonl
```

## P13. Reliability of the mid by band (report 4.12)

NBA (the `cl` helper here returns only `mean` and `se`):

```
jq -s -c '<cl> def pc(f): (map(f) | add) / length * 1000 | round / 10; def br(f): (map(f | . * .) | add) / length * 10000 | round / 10000; map(select((.ask - .bid) < 0.045)) | map(. + {mid: ((.ask + .bid) / 2)}) | map(select(.mid >= 0.80)) | map(. + {b: (if .mid < 0.85 then "a:80-85" elif .mid < 0.88 then "b:85-88" elif .mid < 0.91 then "c:88-91" elif .mid < 0.94 then "d:91-94" elif .mid < 0.97 then "e:94-97" else "f:97+" end)}) | group_by(.b) | map({b: .[0].b, n: length, dates: (map(.dt) | unique | length), mid: pc(.mid), cp: pc(.cp), mp: pc(.mp), hit: pc(.hit), hit_mid: cl(.hit - .mid), hit_cp: cl(.hit - .cp), brier_mid: br(.hit - .mid), brier_cp: br(.hit - .cp)}) | .[]' R/CLA-053_scripts/nba_panel_box.jsonl
```

NCAAB and NHL use `R/CLA-103_scripts/panel_trk.jsonl` with the same bands on `.m`, the filter
`select(.a != null and .m != null and .c != null and .y != null and .a < 1 and ((.a - .m) * 200 | round) <= 4 and .m >= 0.80 and (.sp == "ncaab" or .sp == "nhl"))`,
`cl` grouped by `.d`, and `group_by([.sp, .b])`.

## P12. Scribd batch 8 screen (report 2.6)

`B8` stands for `research/discovery/scribd_docs/corpus/freebuff_batches/batch_08.md`. The file has no
extraction JSON. Titles (a grep pattern containing the hash character is refused, so match two wildcard
characters):

```
grep -E "^.. \[[0-9]+" B8 | cut -c1-110
grep -o -E "bucket: [a-z_]+" B8 | sort | uniq -c
```

Open chosen chunks by document id and chunk number (a dot stands in for the hash character):

```
jq -R -s -r 'split("\n## [") | map(select(test("^(402614380.4|672678101.42|1066791803.17)\\]"))) | map("=== " + .[0:2300]) | .[]' B8
```

Chunks opened at about 2,000 characters: 402614380.4, 672678101.42, 1066791803.17, 483584048.31,
1078985102.20, 1042100496.6, 1042100496.10, 1075110457.7, 1029114641.1, 882364534.7, 916539766.5,
897401204.0, 498725729.3, 365833853.4, 890723443.27, 750713453.9, 667369573.7, 994119865.6, 821939461.2.
Untitled chunks opened at about 420 characters to classify them: 728733679.5, 352256118.6, 1104985057.1,
1104982527.2, 1104982443.4, 1101120060.34, 1098601551.33, 1076878440.8, 1069618256.32, 1050370107.0,
1047613046.1, 1037685321.2, 1036187742.1. The eight-group classification in the report was made by hand
from the 139 titles plus these reads.

## Re-run log (Worker 2, Dec 26, from 10:02 PM PT)

The first run ended at a provider lockout right after its last report edit. The re-run executed P1–P11
again, plus the prose-only items of P7, the side-by-half table of P1 and the ticket view and wide-leg
profile of P4.

- P1–P9: every printed value in report sections 4.1–4.9 reproduced.
- P10, P11: the first run used unrounded tercile cuts that were not saved. The report tables were replaced
  with the output of the programs above (cuts as printed). Up to 41 rows moved between neighbouring cells;
  no estimate moved by more than 0.4 points.
- P4: `select(.spread >= 0.045)` before `unique_by` gives 106 legs (any wide placement); the table program
  applies `unique_by` first and so shows 104 (two legs are represented by a tighter placement on another
  ticket). The first draft explained the difference as a missing ask; that was wrong, all 106 have an ask.
- `python3 cla125_quote_quality.py` was refused again. The vectors were traced by hand a second time.

## Prototype

`cla125_quote_quality.py` implements sections 6.1–6.3 (quote class, mid anchor, Protected twin anchor,
shadow row). It was **not executed** in this session. Run `python3 cla125_quote_quality.py`; it prints
`{"vectors": 8, "status": "ok"}` if the eight hand-computed vectors pass.
