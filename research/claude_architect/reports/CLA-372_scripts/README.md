# CLA-372 scripts: leg-selection rules from the Dec 24 "Current gaps"

Worker 5, 2026-12-27, 8:34–9:15 PM PT. Read-only. Every number in the report came from single-line inline `jq` programs run on extracts that other briefs had already saved (listed below). `python3` was refused in this runner ("requires approval"), so the Python in the report is a specification and has **not been executed**. No SQLite database was opened. No result for a game dated Dec 27 or later was read (every input stops at Dec 26).

## Inputs (not copied; paths relative to `research/claude_architect/reports/`)

| Input | Rows used | Content |
|---|---|---|
| `CLA-079_scripts/obs.jsonl` | 298 pregame all-core fills, posted 25x+, Nov 1 – Dec 26 (18 placement days) | Fill price `P`, product of asks `A`, legs `n`, `n_games`, `max_per_game`, `sports`, `n_prot` |
| `CLA-359_scripts/placed_legs_d26.jsonl` | 5,789 unique placed legs, ask 80–99c, Nov 15 – Dec 26 (NCAAB, tagged `cbb`, reported apart) | ticker, series, side, sport, game, ask, result |
| `CLA-274_scripts/panel_trk26.jsonl` | 26,977 graded tracked legs, Dec 3 – Dec 26 (NBA, NCAAB, NHL) | ask, bid, mid, `cal_p`, result |
| `CLA-361_scripts/tickets.jsonl` | 162 fully priced, graded placed tickets, 5,784 ticket-legs | legs with ask, result, class, same-game count `kg` |
| `CLA-088_scripts/legs_all.jsonl` | 1,040 graded legs on 16-leg Dabble slips, 49 complete slips | `pf` (probability used), `q`, `psrc`, result |

Trap: in `placed_legs_d26.jsonl` NCAAB is `sport == "cbb"`, not `"ncaab"`. A filter on `"ncaab"` keeps every NCAAB leg. In `obs.jsonl` the `sports` keys are upper case (`NCAAB`).

## Programs (paste inline; `jq -f` is refused). Path prefix `R=/workspace/master-betting/research/claude_architect/reports`.

**P5 — pricing structure OLS, date-clustered sandwich** (input `CLA-079_scripts/obs.jsonl`):

```
jq -s -c 'def inv: length as $n | [range(0;$n) as $i | .[$i] + [range(0;$n) | if . == $i then 1 else 0 end]] | reduce range(0;$n) as $c (.; (.[$c][$c]) as $p | .[$c] = (.[$c] | map(. / $p)) | .[$c] as $rc | [range(0;$n) as $r | if $r == $c then .[$r] else (.[$r][$c]) as $f | [range(0; 2*$n) as $j | .[$r][$j] - $f * $rc[$j]] end]) | map(.[$n:]); def mv($M; $v): [ $M[] | [., $v] | transpose | map(.[0]*.[1]) | add ]; map(select(.A != null and .P != null and .P > 0 and .n != null and .n_priced == .n and .all_core and (.in_game|not) and (1/.P) >= 25 and .day >= "2026-11-01")) | map({d: .day, y: ((.A/.P)|log), x: [1, ((1/.A)|log), (if (.max_per_game/.n) > 0.25 then 1 else 0 end), (if (.sports|length) >= 2 then 1 else 0 end), (if .n > 30 then 1 else 0 end), (if .day >= "2026-12-01" then 1 else 0 end), (if .n_games <= 3 then 1 else 0 end)]}) as $R | ($R[0].x|length) as $k | ([range(0;$k) as $i | [range(0;$k) as $j | ($R | map(.x[$i]*.x[$j]) | add)]] | inv) as $Ai | ([range(0;$k) as $i | ($R | map(.x[$i]*.y) | add)]) as $xy | mv($Ai; $xy) as $b | ($R | map(.e = (.y - ([.x, $b] | transpose | map(.[0]*.[1]) | add)))) as $E | ($E | group_by(.d) | map([range(0;$k) as $i | (map(.x[$i]*.e)|add)])) as $G | ([range(0;$k) as $i | [range(0;$k) as $j | ($G | map(.[$i]*.[$j]) | add)]]) as $Mt | ([range(0;$k) as $i | [range(0;$k) as $j | ([range(0;$k) as $a | $Ai[$i][$a] * ([range(0;$k) as $c | $Mt[$a][$c] * $Ai[$c][$j]] | add)] | add)]]) as $V | {N: ($R|length), days: ($G|length), b: ($b|map(.*1000|round/1000)), se: ([range(0;$k) as $i | ($V[$i][$i]|sqrt*1000|round/1000)])}'
```

Check: N 298, days 18, b `[1.873,-0.391,-0.427,-0.197,-0.015,0.07,0.073]`, se `[0.337,0.044,0.114,0.13,0.044,0.144,0.065]` (const, ln fair, share>25%, 2+ sports, legs>30, December, games<=3).

**P6 — walk-forward split**: same `inv`, `mv`; `def fit` = the normal-equation solve; regressors `[1, ln fair, share>25%, 2+ sports]`; train `.d < "2026-12-14"`, test the rest; MSE of the fair-only prediction vs fair+structure on test. Check: ntr 197, nte 101, train b `[2.079,-0.421,-0.369,-0.196]`, test refit `[1.788,-0.361,-0.475,-0.191]`, MSE 0.270 vs 0.171.

**P7 — share bins** (P5 with regressors `[1, ln fair, 0.10<s<=0.25, 0.25<s<=0.40, s>0.40, 2+ sports, December]`). Check: counts 38/156/68/36; b `[1.955,-0.387,-0.132,-0.529,-0.442,-0.215,0.069]`, se `[0.293,0.043,0.103,0.097,0.144,0.122,0.131]`.

**P8 — placed legs, class x band x half** (input `CLA-359_scripts/placed_legs_d26.jsonl`):

```
jq -s -c 'def C: (map(.y - .ask)|add) as $s | length as $n | (group_by(.gm) | map((map(.y - .ask)|add)) | map(.*.) | add | sqrt) as $se | {n: $n, hit: ((map(.y)|add/$n)*1000|round/10), ask: ((map(.ask)|add/$n)*1000|round/10), gap_pp: ($s/$n*1000|round/10), se_pp: ($se/$n*1000|round/10), br: ((map(pow(.y-.ask;2))|add/$n)*10000|round/10000)}; map(select(.ask != null and .ask >= 0.80 and .ask <= 0.99 and .date >= "2026-11-15")) | map(select(.sport != "cbb" and .sport != "ncaab")) | map(.pr = (.t|test("PROT-")) | .cl = (if .pr then "PROT_YES" elif (.series|test("GAME|SPREAD|TOTAL")) then "LINE_" + (.side|ascii_upcase) else "PLAYER_" + (.side|ascii_upcase) end) | .b = (if .ask < 0.85 then "a80-84" elif .ask < 0.90 then "b85-89" elif .ask < 0.96 then "c90-95" else "d96-99" end) | .h = (if .date <= "2026-12-19" then "train" else "test" end)) | group_by([.cl,.b,.h]) | map({k: [.[0].cl,.[0].b,.[0].h]} + C) | map(select(.n >= 25))'
```

Check: `PROT_YES c90-95 test` n 286, hit 85.0, ask 92.3, gap −7.4, se 2.7; `PROT_YES d96-99 test` 92 of 92.

**P10 — NBA NO replication**: P8 filtered to `sport == "nba" and side == "no"` and not `PROT`, grouped by line/player x half. Check: player train 1,118 legs +0.2 pp (se 1.0), test 643 +0.8 (1.4); line train 69 +1.9, test 140 −0.3.

**P11 — tracked anchors** (input `CLA-274_scripts/panel_trk26.jsonl`): legs with a, b, m, c present, mid 0.85–0.995, width <= 5c; band by mid; halves at Dec 18; Brier of mid, ask, `cal_p`, `min(cal_p, mid)`; game-clustered SE of hit − mid.

**P12 — drag by class x band**: P8 without the half split; `kappa = ln(hit)/ln(ask)` (report calls this `burn`), `drag_per_lnX = ln(hit/ask)/ln(1/ask)`.

**P13 — veto attribution** (input `CLA-361_scripts/tickets.jsonl`):

```
jq -s -c 'def veto: if .cls == "PROT_YES" and .a < 0.96 then "V1_prot_lt96" elif (.cls|test("NO")) and (.cls|test("PLAYER")) and .a >= 0.96 then "V2_no_filler96" elif (.cls|test("LINE|GAME|TOTAL|SPREAD|TAIL")) and .a < 0.85 then "V3_line_lt85" elif .sp == "ncaab" or .sp == "cbb" then "V4_ncaab" elif .kg > (0.25 * .N) and .kg > 3 then "V5_sg_share" else "OK" end; map(. as $t | .legs | map(. + {N: ($t.n), pd: $t.pd, tk: $t.tk})) | add | map(.v = veto) | group_by(.v) | map({v: .[0].v, n: length, hit: ((map(.y)|add/length)*1000|round/10), ask: ((map(.a)|add/length)*1000|round/10), misses: (map(1-.y)|add), exp_miss_ask: ((map(1-.a)|add)*10|round/10), lnX: ((map((1/.a)|log)|add)*10|round/10)})'
```

Check: OK 3,008 legs, 453 misses vs 430.6; V1 614 legs, 116 vs 73.3; V2 68, 7 vs 2.5; V3 377, 94 vs 84.9; V4 758, 91 vs 81.4; V5 959, 139 vs 128.2.

**P14 — ticket attribution**: same veto (V1–V4 only) per ticket; counts of tickets with 0 admitted misses. Check: 162 tickets, 2 wins, 6 lost only to vetoed legs, 102 tickets carried a vetoed leg, mean 4.07 admitted and 1.48 vetoed misses per ticket.

**P15 — Dabble** (input `CLA-088_scripts/legs_all.jsonl`): `size == 16`, `hit` and `pf` present; by `pf` band, league x side, `psrc`; complete-slip hit distribution. Check: 1,040 legs, hit 65.0 vs pf 66.3; pf 80%+ 121 legs hit 88.4 vs 87.9; `manifest_model_p` 410 legs hit 56.6 vs 65.0; 49 slips, best 15 of 16 (once).

**P16 — ticket excess misses by same-game share x half** (input `CLA-361_scripts/tickets.jsonl`): share = max `kg` / `n`. Check: share <= 25%: +0.43 (95 tickets, to Dec 19), +1.28 (14, Dec 20–26); share > 25%: +0.41 (32), +1.28 (21).

**Rung table**: `jq -c '[ (100,250,500,1000) as $M | ... ]' <<< '{}'` with `ln F = (ln M − (1.955 + 0.069 + s)) / 0.613`, P(win) = `F^-(1.06)`; body in report section 6.

## Files written

- `README.md` (this file)
- `multiple_testing_ledger.jsonl` — 16 families, 179 cells, 4 confirmatory tests; nothing promoted.
