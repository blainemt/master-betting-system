# CLA-889 scripts: live and sharp-market layer on the CLA-792 mid gate (pass 3)

Every number in `../cla-889_live_and_sharp_market_integration_follow_through_on_report_c.md` comes from the inline `jq` programs below (jq 1.7), run on 2026-12-30 between about 02:55 and 03:07 AM PT with absolute paths. No database was opened. `python3` needed approval in this runner, so `cla889_live_gate.py` is an **unexecuted** prototype. All graded rows carry a slate date of Dec 26, 2026 or earlier (see caution C3 on how that filter is applied).

## Inputs (all reused, none rebuilt)

| File | Rows | Role |
|---|---:|---|
| `CLA-675_scripts/paths.jsonl` | 32,356 | Full pre-tip tracker quote path per standard-series leg: `l` = `TICKER:side`, `tip`, `q` = list of `[t, ask, bid, cal_p, injury, proj_min, model_generated]`. **Times are Pacific wall-clock parsed as UTC, so the true epoch is `t + 28,800 s`** (same for `tip`) |
| `CLA-765_scripts/l765.jsonl` | 10,953 | Placed ticket-legs with the placer's own bid `b` and ask `a` at placement, class `cls`, outcome `y`, game, news flags (`tmN`, `tmK`, `nk`, `nkap`, `nkall`), stored `lead` (minutes to tip) and placement epoch `T` |
| `CLA-873_scripts/legs873.jsonl` | 10,953 | Same legs with the repaired clock: `lead2`, `clk` (stored / order_created / T_validated_pre23 / none), phase `ph`, `frac`. Key = `ticket` + `leg` (`TICKER:side`) |
| `CLA-875_scripts/j875g.jsonl` | 1,676 | Unique NBA player legs Dec 21–26 with the team-signed DraftKings spread move `mv` (now − open; positive = against the player's team) and total move `tmv`. Only `mv` is taken from it |
| `CLA-878_scripts/nhl_g878.jsonl` | 139 games | NHL 2026-27 games (Nov 27–Dec 21) with the DraftKings total `T` and final goals `hg`, `ag` |

## The clock trap (why `x1.jsonl` is superseded)

`l765.T` is Pacific time mislabelled as UTC on part of Dec 23 and on all Dec 25 and Dec 26 rows (CLA-873). The first join (`x1.jsonl`) used raw `T`, so its as-of quotes were read 8 hours too early on those rows. **`x1.jsonl` is SUPERSEDED; do not use it.** It is kept only as the input of the diagnostic below.

`x2.jsonl` takes the placement clock from `legs873.lead2` instead:

```
Tc = (paths.tip + 28800) − lead2 · 60          # true placement epoch
as-of quote = last paths quote with (t + 28800) ≤ Tc
```

Diagnostic that exposed the trap (run on `x1.jsonl`; `l2` = lead implied by raw `T`):

```
jq -s -c 'map(select(.T != null and .tipT != null) | . + {l2: (((.tipT - .T) / 60) | round)}) | group_by(.d) | map({d: .[0].d, n: length, lead_null: (map(select(.lead == null)) | length), same: (map(select(.lead != null and ((.lead - .l2) | fabs) < 3)) | length), off480: (map(select(.lead != null and ((.l2 - .lead) > 470) and ((.l2 - .lead) < 490))) | length), other: (map(select(.lead != null and ((.lead - .l2) | fabs) >= 3 and (((.l2 - .lead) > 470 and (.l2 - .lead) < 490) | not))) | length), tags_off: (map(select(.lead != null and (.l2 - .lead) > 470) | .tag) | unique | .[0:8]), tags_null: (map(select(.lead == null) | .tag) | unique | .[0:12])}) | map(select(.d > "2026-12-20")) | .[]' /workspace/master-betting/research/claude_architect/reports/CLA-889_scripts/x1.jsonl
```

Result: Dec 21 1,148 of 1,148 agree; Dec 22 122 of 122 agree; Dec 23 471 agree and 185 are off by exactly 480 min (tags `D23N_*`, `D23_LIVE_*`); Dec 25 387 of 387 off by 480 min; Dec 26 all 1,162 joined rows have a null stored lead (clock only in `legs873`, `clk = order_created`).

## Fields added in `x2.jsonl` (one row per `l765` row with `d < 2026-12-27`)

| Field | Meaning |
|---|---|
| `prot` | Series token ends with `PROT` (suffix test on `ticker.split("-")[0]`, so the player name Protas cannot match) |
| `ld` | Repaired lead in minutes to tip (`legs873.lead2`); negative = placed in play; null = no clock |
| `clk`, `ph`, `frac` | Clock source, phase label (`P_120p`, `P_30_120`, `P_0_30`, `L_0_20`, `L_20_60`, `L_60p`, `UNK`) and game fraction, copied from `legs873` |
| `Tc` | True placement epoch = tracker tip − `ld`·60. **Null when the leg has no standard-series quote path** (NFL, game lines, about 22% of NBA props, 57% of NHL NO rows) or no clock |
| `sml`, `swl` | Last pre-tip standard-series mid (exact half-cents) and width in cents. For `*PROT` legs this is the standard twin (series with the `PROT` suffix stripped) |
| `sma`, `swa` | Standard-series mid and width **as of placement** (last quote at or before `Tc`). For in-play placements this equals the last pre-tip quote |
| `sage` | Age in minutes of that as-of quote at placement |
| `nq` | Number of pre-tip quotes on the path (0 = no path) |

The placer's own-book mid is not stored; every program derives it as `pmid = round((a + b)·100)/200` (exact half-cents; the stored `mid` is a raw float and `(0.91 + 0.89)/2` is `0.8999999999999999`).

## Programs (verbatim, each with its output file)

### x2 build → `x2.jsonl`

```
cat /workspace/master-betting/research/claude_architect/reports/CLA-675_scripts/paths.jsonl /workspace/master-betting/research/claude_architect/reports/CLA-873_scripts/legs873.jsonl /workspace/master-betting/research/claude_architect/reports/CLA-765_scripts/l765.jsonl | jq -n -c 'reduce inputs as $r ({P:{}, C:{}, L:[]}; if ($r|has("clk")) then .C[$r.ticket + "|" + $r.leg] = {ld: $r.lead2, clk: $r.clk, ph: $r.ph, frac: $r.frac} elif ($r|has("q")) then .P[$r.l] = {tip: ($r.tip + 28800), q: ($r.q | map([.[0] + 28800, .[1], .[2]]))} elif ($r|has("ticket")) then (if $r.d < "2026-12-27" then .L += [$r] else . end) else . end) | . as $S | $S.L[] | . as $x | (.tk | split("-")) as $p | ($p[0] | endswith("PROT")) as $prot | (if $prot then ($p[0] | .[0:(length - 4)]) else $p[0] end) as $ser | (([$ser] + $p[1:] | join("-")) + ":" + .sd) as $key | ($S.P[$key]) as $pp | ($S.C[.ticket + "|" + .tk + ":" + .sd]) as $c | (if $c == null then null else $c.ld end) as $ld | (if ($pp == null or $ld == null) then null else ($pp.tip - $ld * 60) end) as $Tc | (if $pp == null then null else ($pp.q | last) end) as $z | (if $Tc == null then null else ($pp.q | map(select($Tc >= .[0])) | last) end) as $q0 | $x + {prot: $prot, ld: $ld, clk: (if $c == null then null else $c.clk end), ph: (if $c == null then null else $c.ph end), frac: (if $c == null then null else $c.frac end), Tc: $Tc, sml: (if $z == null then null else ((($z[1] + $z[2]) * 50 | round) / 100) end), swl: (if $z == null then null else (($z[1] - $z[2]) * 100 | round) end), sma: (if $q0 == null then null else ((($q0[1] + $q0[2]) * 100 | round) / 200) end), swa: (if $q0 == null then null else (($q0[1] - $q0[2]) * 100 | round) end), sage: (if $q0 == null then null else ((($Tc - $q0[0]) / 60) | round) end), nq: (if $pp == null then 0 else ($pp.q | length) end)} | . + {sml: (if $z == null then null else ((($z[1] + $z[2]) * 100 | round) / 200) end)}' > /workspace/master-betting/research/claude_architect/reports/CLA-889_scripts/x2.jsonl
```

The first `sml` expression (whole cents) is overwritten by the trailing `. + {sml: …}` (exact half-cents); the stored value is the half-cent one.

### Gate split under three mid definitions → `a1_split.jsonl`

Per sport × class with more than 100 ticket-legs at ask ≥ 0.90. `TL` = ticket-legs, `UL` = unique legs (first placement), `_pre` = pregame first placement (`ld > 0`). Arms: mid ≥ 0.90 (`P`) vs mid < 0.90 (`F`); `z` is the game-clustered z of the difference in hit rates.

```
jq -s -c 'def r1: (. * 1000 | round) / 10; def arm($R): {n: ($R|length), g: ($R|map(.game)|unique|length), hit: ((($R|map(.y)|add) / ($R|length)) | r1), ask: ((($R|map(.a)|add) / ($R|length)) | r1)}; def split($R; f): ($R | map(select(f != null))) as $J | ($J | map(select(f >= 0.90))) as $P | ($J | map(select(f < 0.90))) as $F | if (($P|length) < 5 or ($F|length) < 5) then {nP: ($P|length), nF: ($F|length)} else ((($P|map(.y)|add) / ($P|length))) as $mp | ((($F|map(.y)|add) / ($F|length))) as $mf | ($P|length) as $np | ($F|length) as $nf | ($J | group_by(.game) | map((((map(select(f >= 0.90) | .y - $mp) | add) // 0) / $np) - (((map(select(f < 0.90) | .y - $mf) | add) // 0) / $nf)) | map(. * .) | add) as $v | ($J|map(.game)|unique|length) as $G | {P: arm($P), F: arm($F), gap: (($mp - $mf) | r1), z: (if $v > 0 then ((($mp - $mf) / (($v * $G / ($G - 1)) | sqrt)) * 100 | round / 100) else null end)} end; map(select(.a != null and .a >= 0.90 and .y != null) | . + {pmid: (if .b != null then (((.a + .b) * 100 | round) / 200) else null end)}) | group_by(.sport + "|" + .cls) | map(select(length > 100)) | map(. as $TL | ($TL | group_by(.d + .tk + .sd) | map(sort_by(.Tc // 9999999999999) | .[0])) as $UL | ($UL | map(select(.ld != null and .ld > 0))) as $PRE | {k: ($TL[0].sport + "|" + $TL[0].cls), TL_n: ($TL|length), UL_n: ($UL|length), UL_pre_n: ($PRE|length), TL_sml: split($TL; .sml), UL_sml: split($UL; .sml), TL_sma: split($TL; .sma), UL_sma: split($UL; .sma), UL_sma_pre: split($PRE; .sma), TL_pmid: split($TL; .pmid), UL_pmid: split($UL; .pmid), UL_pmid_pre: split($PRE; .pmid)}) | .[]' /workspace/master-betting/research/claude_architect/reports/CLA-889_scripts/x2.jsonl > /workspace/master-betting/research/claude_architect/reports/CLA-889_scripts/a1_split.jsonl
```

(The file was first written from `x1.jsonl` with `.T` and `.mid` in place of `.Tc` and `.pmid`; that version was overwritten by this one.)

### Staleness, drift and lead cells → `a3_timing.json`

Unique pregame NBA legs at ask ≥ 0.90 with both an as-of and a last standard mid (957 legs, 86 games). `xr` = pass/fail at placement followed by pass/fail at the last pre-tip quote (`PF` = passed at placement, failed later).

```
jq -s -c 'def r1: (. * 1000 | round) / 10; def cz($R; f): ($R|length) as $N | if $N < 2 then null else (($R|map(f)|add) / $N) as $mu | ($R|group_by(.game)|map(((map(f)|add) - $mu * length) | . * .)|add) as $v | ($R|map(.game)|unique|length) as $G | {d: ($mu | r1), z: (if ($v > 0 and $G > 1) then ((($mu * $N) / ((($G / ($G - 1)) * $v) | sqrt)) * 100 | round / 100) else null end)} end; def cell($R): ($R|length) as $N | if $N == 0 then {n: 0} else {n: $N, g: ($R|map(.game)|unique|length), hit: ((($R|map(.y)|add) / $N) | r1), ask: ((($R|map(.a)|add) / $N) | r1), sma: ((($R|map(.sma)|add) / $N) | r1), sml: ((($R|map(.sml)|add) / $N) | r1), v_ask: cz($R; .y - .a), v_sma: cz($R; .y - .sma), v_sml: cz($R; .y - .sml)} end; map(select(.sport == "nba" and .a != null and .a >= 0.90 and .y != null and .sma != null and .sml != null and .ld != null and .ld > 0)) | group_by(.d + .tk + .sd) | map(sort_by(.Tc) | .[0]) | map(. + {ab: (if .sage < 30 then "a_lt30" elif .sage < 90 then "b_30_90" else "c_90p" end), xr: ((if .sma >= 0.90 then "P" else "F" end) + (if .sml >= 0.90 then "P" else "F" end)), dr: (if (.sml - .sma) < -0.0199 then "a_down2" elif (.sml - .sma) > 0.0199 then "c_up2" else "b_flat" end), lb: (if .ld < 60 then "a_lt60" elif .ld < 180 then "b_60_180" elif .ld < 480 then "c_180_480" else "d_480p" end)}) | . as $A | {all: cell($A), prot: cell($A | map(select(.cls == "PROT_FLOOR_YES"))), by_age: ($A | group_by(.ab) | map({k: .[0].ab} + cell(.))), by_age_gate: ($A | group_by(.ab + "|" + .xr[0:1]) | map({k: (.[0].ab + "|" + .[0].xr[0:1])} + cell(.))), by_cross: ($A | group_by(.xr) | map({k: .[0].xr} + cell(.))), by_cross_prot: ($A | map(select(.cls == "PROT_FLOOR_YES")) | group_by(.xr) | map({k: .[0].xr} + cell(.))), by_drift: ($A | group_by(.dr) | map({k: .[0].dr} + cell(.))), by_lead: ($A | group_by(.lb) | map({k: .[0].lb} + cell(.))), by_lead_gate: ($A | group_by(.lb + "|" + .xr[0:1]) | map({k: (.[0].lb + "|" + .[0].xr[0:1])} + cell(.)))}' /workspace/master-betting/research/claude_architect/reports/CLA-889_scripts/x2.jsonl > /workspace/master-betting/research/claude_architect/reports/CLA-889_scripts/a3_timing.json
```

### Pooled NBA split by half and date, Brier by anchor → `b1_pooled.json`

Unique legs first, then pregame, then ask ≥ 0.90 (`$U`, 1,247 legs) or ask ≥ 0.85 for the Brier rows. Brier differences `d` are in 1e-3.

```
jq -s -c 'def r1: (. * 1000 | round) / 10; def arm($R): {n: ($R|length), g: ($R|map(.game)|unique|length), hit: ((($R|map(.y)|add) / ($R|length)) | r1), ask: ((($R|map(.a)|add) / ($R|length)) | r1)}; def split($R; f): ($R | map(select(f != null))) as $J | ($J | map(select(f >= 0.90))) as $P | ($J | map(select(f < 0.90))) as $F | if (($P|length) < 5 or ($F|length) < 5) then {nP: ($P|length), nF: ($F|length)} else ((($P|map(.y)|add) / ($P|length))) as $mp | ((($F|map(.y)|add) / ($F|length))) as $mf | ($P|length) as $np | ($F|length) as $nf | ($J | group_by(.game) | map((((map(select(f >= 0.90) | .y - $mp) | add) // 0) / $np) - (((map(select(f < 0.90) | .y - $mf) | add) // 0) / $nf)) | map(. * .) | add) as $v | ($J|map(.game)|unique|length) as $G | {P: arm($P), F: arm($F), gap: (($mp - $mf) | r1), z: (if $v > 0 then ((($mp - $mf) / (($v * $G / ($G - 1)) | sqrt)) * 100 | round / 100) else null end)} end; def cz2($R; f): ($R|length) as $N | if $N < 2 then null else (($R|map(f)|add) / $N) as $mu | ($R|group_by(.game)|map(((map(f)|add) - $mu * length) | . * .)|add) as $v | ($R|map(.game)|unique|length) as $G | {d: (($mu * 100000 | round) / 100), z: (if ($v > 0 and $G > 1) then ((($mu * $N) / ((($G / ($G - 1)) * $v) | sqrt)) * 100 | round / 100) else null end)} end; def sq: . * .; def br($R): ($R | map(select(.sma != null and .pmid != null and .sml != null))) as $B | ($B|length) as $N | if $N < 10 then {n: $N} else {n: $N, g: ($B|map(.game)|unique|length), hit: ((($B|map(.y)|add) / $N) | r1), b_ask: ((($B|map((.y - .a) | sq)|add) / $N * 10000 | round) / 10000), b_pmid: ((($B|map((.y - .pmid) | sq)|add) / $N * 10000 | round) / 10000), b_sma: ((($B|map((.y - .sma) | sq)|add) / $N * 10000 | round) / 10000), b_sml: ((($B|map((.y - .sml) | sq)|add) / $N * 10000 | round) / 10000), pmid_vs_ask: cz2($B; ((.y - .pmid) | sq) - ((.y - .a) | sq)), sma_vs_ask: cz2($B; ((.y - .sma) | sq) - ((.y - .a) | sq)), sma_vs_pmid: cz2($B; ((.y - .sma) | sq) - ((.y - .pmid) | sq)), sml_vs_sma: cz2($B; ((.y - .sml) | sq) - ((.y - .sma) | sq))} end; map(select(.sport == "nba" and (.cls == "PROT_FLOOR_YES" or .cls == "STD_PROP_YES" or .cls == "PROP_CEILING_NO") and .a != null and .y != null) | . + {pmid: (if .b != null then (((.a + .b) * 100 | round) / 200) else null end)}) | group_by(.d + .tk + .sd) | map(sort_by(.Tc // 9999999999999) | .[0]) | map(select(.ld != null and .ld > 0)) as $ALL | ($ALL | map(select(.a >= 0.90))) as $U | {n_all: ($ALL|length), n90: ($U|length), pool_sma: split($U; .sma), pool_pmid: split($U; .pmid), pool_sml: split($U; .sml), yes_sma: split(($U|map(select(.sd == "yes"))); .sma), yes_pmid: split(($U|map(select(.sd == "yes"))); .pmid), h1_pmid: split(($U | map(select(.d < "2026-12-20"))); .pmid), h2_pmid: split(($U|map(select(.d > "2026-12-20"))); .pmid), h1_sma: split(($U | map(select(.d < "2026-12-20"))); .sma), h2_sma: split(($U|map(select(.d > "2026-12-20"))); .sma), bydate_pmid: ($U | group_by(.d) | map({d: .[0].d} + split(.; .pmid))), brier85: br($ALL | map(select(.a >= 0.85))), brier85_h1: br($ALL | map(select(.a >= 0.85 and .d < "2026-12-20"))), brier85_h2: br($ALL | map(select(.a >= 0.85 and .d > "2026-12-20"))), brier85_prot: br($ALL | map(select(.a >= 0.85 and .cls == "PROT_FLOOR_YES"))), brier85_no: br($ALL | map(select(.a >= 0.85 and .cls == "PROP_CEILING_NO")))}' /workspace/master-betting/research/claude_architect/reports/CLA-889_scripts/x2.jsonl > /workspace/master-betting/research/claude_architect/reports/CLA-889_scripts/b1_pooled.json
```

### Phase × class on unique legs, `*PROT` band tables → `b2_phase.json`

NBA, NFL and NHL only. Ask ≥ 0.85 rows, then unique, then cells. `pz` ∈ PRE / LIVE_0_20 (first 20 minutes of play) / LIVE_20p / UNK.

```
jq -s -c 'def r1: (. * 1000 | round) / 10; def cz($R; f): ($R|length) as $N | if $N < 2 then null else (($R|map(f)|add) / $N) as $mu | ($R|group_by(.game)|map(((map(f)|add) - $mu * length) | . * .)|add) as $v | ($R|map(.game)|unique|length) as $G | {d: ($mu | r1), z: (if ($v > 0 and $G > 1) then ((($mu * $N) / ((($G / ($G - 1)) * $v) | sqrt)) * 100 | round / 100) else null end)} end; def cell($R): ($R|length) as $N | if $N == 0 then {n: 0} else ($R | map(select(.pmid != null))) as $M | {n: $N, g: ($R|map(.game)|unique|length), hit: ((($R|map(.y)|add) / $N) | r1), ask: ((($R|map(.a)|add) / $N) | r1), v_ask: cz($R; .y - .a), n_pm: ($M|length), v_pmid: cz($M; .y - .pmid)} end; def grp: if .cls == "PROT_FLOOR_YES" then (.sport + "|PROT_YES") elif .cls == "STD_PROP_YES" then (.sport + "|STD_YES") elif .cls == "PROP_CEILING_NO" then (.sport + "|PLAYER_NO") elif (.cls == "TAIL_TOTAL_NO" or .cls == "ALT_SPREAD_NO") then (.sport + "|BOOSTER_NO") else (.sport + "|OTHER") end; def phz: if .ph == null or .ph == "UNK" then "UNK" elif (.ph | startswith("P_")) then "PRE" elif .ph == "L_0_20" then "LIVE_0_20" else "LIVE_20p" end; map(select(.sport != "ncaab" and .sport != "ncaaf" and .a != null and .a >= 0.85 and .y != null) | . + {pmid: (if .b != null then (((.a + .b) * 100 | round) / 200) else null end), gp: grp, pz: phz}) | map(select(.gp | endswith("OTHER") | not)) | (group_by(.d + .tk + .sd) | map(sort_by(.Tc // 9999999999999) | .[0])) as $U | {UL: ($U | group_by(.gp + "|" + .pz) | map({k: (.[0].gp + "|" + .[0].pz)} + cell(.))), UL90: ($U | map(select(.a >= 0.90)) | group_by(.gp + "|" + .pz) | map({k: (.[0].gp + "|" + .[0].pz)} + cell(.))), TL90_prot: (map(select(.gp == "nba|PROT_YES" and .a >= 0.90 and .sml != null)) | group_by(.pz + "|" + (if .sml >= 0.90 then "P" else "F" end)) | map({k: (.[0].pz + "|" + (if .[0].sml >= 0.90 then "P" else "F" end))} + cell(.))), UL90_prot: ($U | map(select(.gp == "nba|PROT_YES" and .a >= 0.90 and .sml != null)) | group_by(.pz + "|" + (if .sml >= 0.90 then "P" else "F" end)) | map({k: (.[0].pz + "|" + (if .[0].sml >= 0.90 then "P" else "F" end))} + cell(.))), nfl_prot_band: ($U | map(select(.gp == "nfl|PROT_YES")) | group_by((if .a < 0.90 then "85_90" elif .a < 0.96 then "90_96" else "96p" end) + "|" + .pz) | map({k: ((if .[0].a < 0.90 then "85_90" elif .[0].a < 0.96 then "90_96" else "96p" end) + "|" + .[0].pz)} + cell(.))), nba_prot_band: ($U | map(select(.gp == "nba|PROT_YES")) | group_by((if .a < 0.90 then "85_90" elif .a < 0.96 then "90_96" else "96p" end) + "|" + .pz) | map({k: ((if .[0].a < 0.90 then "85_90" elif .[0].a < 0.96 then "90_96" else "96p" end) + "|" + .[0].pz)} + cell(.)))}' /workspace/master-betting/research/claude_architect/reports/CLA-889_scripts/x2.jsonl > /workspace/master-betting/research/claude_architect/reports/CLA-889_scripts/b2_phase.json
```

### NHL tail-total outcomes by DraftKings total line → printed only (no file)

```
jq -s -c 'map(select(.hg != null and .ag != null and .T != null) | . + {tot: (.hg + .ag)}) | {n: length, dates: [(map(.d) | min), (map(.d) | max)], over95: (map(select(.tot > 9.5)) | length), over85: (map(select(.tot > 8.5)) | length), byT: (group_by(.T) | map({T: .[0].T, n: length, mean_tot: ((map(.tot) | add) / length * 100 | round / 100), over95: (map(select(.tot > 9.5)) | length), over85: (map(select(.tot > 8.5)) | length), over75: (map(select(.tot > 7.5)) | length)}))}' /workspace/master-betting/research/claude_architect/reports/CLA-878_scripts/nhl_g878.jsonl
```

Output: `{"n":139,"dates":["2026-11-27","2026-12-21"],"over95":14,"over85":27,"byT":[{"T":5.5,"n":38,"mean_tot":6.32,"over95":5,"over85":9,"over75":13},{"T":6.5,"n":101,"mean_tot":6.35,"over95":9,"over85":18,"over75":28}]}`

### Mid gate × sportsbook spread move × injury news → `b3_steam_news.json`

NBA, Dec 21–26, unique pregame player legs at ask ≥ 0.85 (1,005 legs). `bs` from `j875g.mv` (≥ 1 point against = AGAINST, ≤ −1 = TOWARD); `gt` = placer mid ≥ 0.90 (`P`), below (`F`) or no bid (`N`); `nw` = INFLIGHT when `nkall` is true (teammate-out news public but not yet in our snapshot), INSNAP when `tmN > 0`, else NONE.

```
cat /workspace/master-betting/research/claude_architect/reports/CLA-875_scripts/j875g.jsonl /workspace/master-betting/research/claude_architect/reports/CLA-889_scripts/x2.jsonl | jq -n -c 'def r1: (. * 1000 | round) / 10; def cz($R; f): ($R|length) as $N | if $N < 2 then null else (($R|map(f)|add) / $N) as $mu | ($R|group_by(.game)|map(((map(f)|add) - $mu * length) | . * .)|add) as $v | ($R|map(.game)|unique|length) as $G | {d: ($mu | r1), z: (if ($v > 0 and $G > 1) then ((($mu * $N) / ((($G / ($G - 1)) * $v) | sqrt)) * 100 | round / 100) else null end)} end; def cell($R): ($R|length) as $N | if $N == 0 then {n: 0} else ($R | map(select(.pmid != null))) as $M | {n: $N, g: ($R|map(.game)|unique|length), hit: ((($R|map(.y)|add) / $N) | r1), ask: ((($R|map(.a)|add) / $N) | r1), v_ask: cz($R; .y - .a), n_pm: ($M|length), v_pmid: cz($M; .y - .pmid)} end; reduce inputs as $r ({G:{}, L:[]}; if ($r|has("ticket")) then .L += [$r] elif ($r|has("mv")) then .G[$r.tk + "|" + $r.sd] = {mv: $r.mv, tmv: $r.tmv} else . end) | . as $S | [$S.L[] | select(.sport == "nba" and .d > "2026-12-20" and (.cls == "PROT_FLOOR_YES" or .cls == "STD_PROP_YES" or .cls == "PROP_CEILING_NO") and .a != null and .y != null) | . + ($S.G[.tk + "|" + .sd] // {mv: null, tmv: null})] | group_by(.d + .tk + .sd) | map(sort_by(.Tc // 9999999999999) | .[0]) | map(select(.ld != null and .ld > 0 and .a >= 0.85)) | map(. + {pmid: (if .b != null then (((.a + .b) * 100 | round) / 200) else null end)}) | map(. + {bs: (if .mv == null then "NA" elif .mv >= 1 then "AGAINST" elif (0 - .mv) >= 1 then "TOWARD" else "FLAT" end), gt: (if .pmid == null then "N" elif .pmid >= 0.90 then "P" else "F" end), nw: (if .nkall == true then "INFLIGHT" elif ((.tmN // 0) > 0) then "INSNAP" else "NONE" end)}) | . as $A | ($A | map(select(.sd == "yes"))) as $Y | ($A | map(select(.sd == "no"))) as $N | {n: ($A|length), yes_bs: ($Y | group_by(.bs) | map({k: .[0].bs} + cell(.))), yes_bs_gate: ($Y | group_by(.bs + "|" + .gt) | map({k: (.[0].bs + "|" + .[0].gt)} + cell(.))), yes_bs_bydate: ($Y | map(select(.bs == "AGAINST")) | group_by(.d) | map({k: .[0].d} + cell(.))), yes_nw: ($Y | group_by(.nw) | map({k: .[0].nw} + cell(.))), yes_nw_gate: ($Y | group_by(.nw + "|" + .gt) | map({k: (.[0].nw + "|" + .[0].gt)} + cell(.))), no_bs: ($N | group_by(.bs) | map({k: .[0].bs} + cell(.))), prot96_bs: ($Y | map(select(.cls == "PROT_FLOOR_YES" and .a >= 0.96)) | group_by(.bs) | map({k: .[0].bs} + cell(.)))}' > /workspace/master-betting/research/claude_architect/reports/CLA-889_scripts/b3_steam_news.json
```

### Ticket-level replay of the flags → `b5_tickets.json`

All graded ticket-legs with an ask (232 tickets, NCAAB included). Flags per ticket-leg: `fmid` = ask ≥ 0.90 and placer mid < 0.90; `l20` = placed in the first 20 minutes of play; `p96` = `*PROT` YES below 96¢; `nc` = NCAAB.

```
jq -s -c 'def r1: (. * 1000 | round) / 10; map(select(.y != null and .a != null) | . + {pmid: (if .b != null then (((.a + .b) * 100 | round) / 200) else null end)}) | map(. + {fmid: (.a >= 0.90 and .pmid != null and .pmid < 0.90), l20: (.ph == "L_0_20"), p96: (.cls == "PROT_FLOOR_YES" and .a < 0.96), nc: (.sport == "ncaab")}) | group_by(.ticket) | map({t: .[0].ticket, d: .[0].d, n: length, m: (map(select(.y == 0)) | length), nf: (map(select(.fmid)) | length), mf: (map(select(.fmid and .y == 0)) | length), nl: (map(select(.l20)) | length), ml: (map(select(.l20 and .y == 0)) | length), np: (map(select(.p96)) | length), mp: (map(select(.p96 and .y == 0)) | length), nany: (map(select(.fmid or .l20 or .p96 or .nc)) | length), many: (map(select((.fmid or .l20 or .p96 or .nc) and .y == 0)) | length), pa: (map(.a | log) | add | exp), pm: (map((.pmid // .a) | log) | add | exp)}) | . as $T | {tickets: length, legs: (map(.n) | add), misses: (map(.m) | add), won: (map(select(.m == 0)) | length), exp_wins_ask: ((map(.pa) | add) * 100 | round / 100), fmid: {legs: (map(.nf) | add), misses: (map(.mf) | add), tickets_with: (map(select(.nf > 0)) | length), sole_cause: (map(select(.m > 0 and .mf == .m)) | length), one_miss_on_flag: (map(select(.m == 1 and .mf == 1)) | length)}, l20: {legs: (map(.nl) | add), misses: (map(.ml) | add), tickets_with: (map(select(.nl > 0)) | length), sole_cause: (map(select(.m > 0 and .ml == .m)) | length)}, p96: {legs: (map(.np) | add), misses: (map(.mp) | add), tickets_with: (map(select(.np > 0)) | length), sole_cause: (map(select(.m > 0 and .mp == .m)) | length)}, any4: {legs: (map(.nany) | add), misses: (map(.many) | add), sole_cause: (map(select(.m > 0 and .many == .m)) | length), clean_tickets: (map(select(.nany == 0)) | length), clean_won: (map(select(.nany == 0 and .m == 0)) | length)}, one_miss: (map(select(.m == 1)) | length), by_nf: (group_by(if .nf == 0 then "0" elif .nf < 3 then "1-2" else "3+" end) | map({k: (if .[0].nf == 0 then "0" elif .[0].nf < 3 then "1-2" else "3+" end), tickets: length, won: (map(select(.m == 0)) | length), legs: ((map(.n) | add) / length * 10 | round / 10), miss_per: ((map(.m) | add) / length * 100 | round / 100), miss_rate: ((map(.m) | add) / (map(.n) | add) | r1)}))}' /workspace/master-betting/research/claude_architect/reports/CLA-889_scripts/x2.jsonl > /workspace/master-betting/research/claude_architect/reports/CLA-889_scripts/b5_tickets.json
```

### Within-ask-band width test, calibration by mid cent → `b6_band_width.json`

Unique pregame NBA player legs with a placer bid, ask 88–95¢. `wb`: `w1_2` is width under 3¢ (includes 0), `w3_4`, `w5p`.

```
jq -s -c 'def r1: (. * 1000 | round) / 10; def cz($R; f): ($R|length) as $N | if $N < 2 then null else (($R|map(f)|add) / $N) as $mu | ($R|group_by(.game)|map(((map(f)|add) - $mu * length) | . * .)|add) as $v | ($R|map(.game)|unique|length) as $G | {d: ($mu | r1), z: (if ($v > 0 and $G > 1) then ((($mu * $N) / ((($G / ($G - 1)) * $v) | sqrt)) * 100 | round / 100) else null end)} end; def cell($R): ($R|length) as $N | if $N == 0 then {n: 0} else {n: $N, g: ($R|map(.game)|unique|length), hit: ((($R|map(.y)|add) / $N) | r1), ask: ((($R|map(.a)|add) / $N) | r1), pmid: ((($R|map(.pmid)|add) / $N) | r1), v_ask: cz($R; .y - .a), v_pmid: cz($R; .y - .pmid)} end; map(select(.sport == "nba" and (.cls == "PROT_FLOOR_YES" or .cls == "STD_PROP_YES" or .cls == "PROP_CEILING_NO") and .a != null and .y != null and .b != null) | . + {pmid: (((.a + .b) * 100 | round) / 200), wc: ((.a - .b) * 100 | round), ac: (.a * 100 | round)}) | group_by(.d + .tk + .sd) | map(sort_by(.Tc // 9999999999999) | .[0]) | map(select(.ld != null and .ld > 0 and .ac >= 88 and 96 > .ac)) | map(. + {ab: (if .ac < 90 then "a88_89" elif .ac < 92 then "b90_91" elif .ac < 94 then "c92_93" else "d94_95" end), wb: (if .wc < 3 then "w1_2" elif .wc < 5 then "w3_4" else "w5p" end)}) | . as $A | {by_ask: ($A | group_by(.ab) | map({k: .[0].ab} + cell(.))), by_ask_width: ($A | group_by(.ab + "|" + .wb) | map({k: (.[0].ab + "|" + .[0].wb)} + cell(.))), by_ask_width_prot: ($A | map(select(.cls == "PROT_FLOOR_YES")) | group_by(.ab + "|" + .wb) | map({k: (.[0].ab + "|" + .[0].wb)} + cell(.))), by_pmid_c: ($A | group_by((.pmid * 100) | floor) | map({k: ((.[0].pmid * 100) | floor)} + cell(.)))}' /workspace/master-betting/research/claude_architect/reports/CLA-889_scripts/x2.jsonl > /workspace/master-betting/research/claude_architect/reports/CLA-889_scripts/b6_band_width.json
```

### Fixed-rule comparison by half → `b7_rules.json`

Unique pregame NBA player legs at ask 90–95¢ (950 legs with a gate mid and width). For `*PROT` legs the gate mid and width are the **standard twin as of placement** (`sma`, `swa`); for the rest they are the placer's own book. R1 = mid ≥ 0.90; R2 = width under 3¢; R3 = both. `keep` passes the rule, `drop` fails it.

```
cat /workspace/master-betting/research/claude_architect/reports/CLA-875_scripts/j875g.jsonl /workspace/master-betting/research/claude_architect/reports/CLA-889_scripts/x2.jsonl | jq -n -c 'def r1: (. * 1000 | round) / 10; def arm($R): if ($R|length) == 0 then {n: 0} else {n: ($R|length), g: ($R|map(.game)|unique|length), hit: ((($R|map(.y)|add) / ($R|length)) | r1), ask: ((($R|map(.a)|add) / ($R|length)) | r1)} end; def sp($R; c): ($R | map(select(c))) as $P | ($R | map(select(c | not))) as $F | if (($P|length) < 5 or ($F|length) < 5) then {keep: arm($P), drop: arm($F)} else ((($P|map(.y)|add) / ($P|length))) as $mp | ((($F|map(.y)|add) / ($F|length))) as $mf | ($P|length) as $np | ($F|length) as $nf | ($R | group_by(.game) | map((((map(select(c) | .y - $mp) | add) // 0) / $np) - (((map(select(c | not) | .y - $mf) | add) // 0) / $nf)) | map(. * .) | add) as $v | ($R|map(.game)|unique|length) as $G | {keep: arm($P), drop: arm($F), gap: (($mp - $mf) | r1), z: (if $v > 0 then ((($mp - $mf) / (($v * $G / ($G - 1)) | sqrt)) * 100 | round / 100) else null end)} end; def rules($R): {R1_mid: sp($R; .gm >= 0.90), R2_tight: sp($R; 3 > .gw), R3_both: sp($R; (.gm >= 0.90) and (3 > .gw))}; reduce inputs as $r ({G:{}, L:[]}; if ($r|has("ticket")) then .L += [$r] elif ($r|has("mv")) then .G[$r.tk + "|" + $r.sd] = {mv: $r.mv} else . end) | . as $S | [$S.L[] | select(.sport == "nba" and (.cls == "PROT_FLOOR_YES" or .cls == "STD_PROP_YES" or .cls == "PROP_CEILING_NO") and .a != null and .y != null) | . + ($S.G[.tk + "|" + .sd] // {mv: null})] | group_by(.d + .tk + .sd) | map(sort_by(.Tc // 9999999999999) | .[0]) | map(select(.ld != null and .ld > 0 and .a >= 0.90 and 0.96 > .a)) | map(. + (if .cls == "PROT_FLOOR_YES" then {gm: .sma, gw: .swa} else {gm: (if .b != null then (((.a + .b) * 100 | round) / 200) else null end), gw: (if .b != null then ((.a - .b) * 100 | round) else null end)} end)) | map(select(.gm != null and .gw != null)) | . as $A | ($A | map(select(.cls != "PROT_FLOOR_YES"))) as $NP | ($A | map(select(.cls == "PROT_FLOOR_YES"))) as $PR | {n: ($A|length), all: rules($A), nonprot: rules($NP), nonprot_h1: rules($NP | map(select(.d < "2026-12-20"))), nonprot_h2: rules($NP | map(select(.d > "2026-12-20"))), prot_twin: rules($PR), prot_twin_by_date: ($PR | group_by(.d) | map({d: .[0].d} + sp(.; .gm >= 0.90))), all_h1: rules($A | map(select(.d < "2026-12-20"))), all_h2: rules($A | map(select(.d > "2026-12-20"))), h2_mid_and_not_against: sp(($A | map(select(.d > "2026-12-20" and .sd == "yes" and .mv != null))); (.gm >= 0.90) and (1 > .mv)), h2_yes_not_against: sp(($A | map(select(.d > "2026-12-20" and .sd == "yes" and .mv != null))); (1 > .mv))}' > /workspace/master-betting/research/claude_architect/reports/CLA-889_scripts/b7_rules.json
```

### Step-by-step decomposition of the CLA-792 `*PROT` split → `b8_prot_decomp.json`

NBA `*PROT` YES rows at ask ≥ 0.90 **with a standard-twin last mid** (1,017 ticket-legs, 298 unique). `ev_keep`, `ev_drop` = hit rate ÷ mean ask per arm.

```
jq -s -c 'def r1: (. * 1000 | round) / 10; def arm($R): if ($R|length) == 0 then {n: 0} else {n: ($R|length), g: ($R|map(.game)|unique|length), hit: ((($R|map(.y)|add) / ($R|length)) | r1), ask: ((($R|map(.a)|add) / ($R|length)) | r1)} end; def sp($R; c): ($R | map(select(c))) as $P | ($R | map(select(c | not))) as $F | if (($P|length) < 5 or ($F|length) < 5) then {keep: arm($P), drop: arm($F)} else ((($P|map(.y)|add) / ($P|length))) as $mp | ((($F|map(.y)|add) / ($F|length))) as $mf | ($P|length) as $np | ($F|length) as $nf | ($R | group_by(.game) | map((((map(select(c) | .y - $mp) | add) // 0) / $np) - (((map(select(c | not) | .y - $mf) | add) // 0) / $nf)) | map(. * .) | add) as $v | ($R|map(.game)|unique|length) as $G | {keep: arm($P), drop: arm($F), gap: (($mp - $mf) | r1), z: (if $v > 0 then ((($mp - $mf) / (($v * $G / ($G - 1)) | sqrt)) * 100 | round / 100) else null end), ev_keep: ((($mp) / (($P|map(.a)|add) / $np)) * 1000 | round / 1000), ev_drop: ((($mf) / (($F|map(.a)|add) / $nf)) * 1000 | round / 1000)} end; map(select(.sport == "nba" and .cls == "PROT_FLOOR_YES" and .a != null and .a >= 0.90 and .y != null and .sml != null)) | . as $TL | ($TL | group_by(.d + .tk + .sd) | map(sort_by(.Tc // 9999999999999) | .[0])) as $UL | {s1_TL_all: sp($TL; .sml >= 0.90), s2_TL_no96: sp(($TL | map(select(0.96 > .a))); .sml >= 0.90), s3_TL_no96_pre: sp(($TL | map(select(0.96 > .a and .ld != null and .ld > 0))); .sml >= 0.90), s4_UL_no96_pre_last: sp(($UL | map(select(0.96 > .a and .ld != null and .ld > 0))); .sml >= 0.90), s5_UL_no96_pre_asof: sp(($UL | map(select(0.96 > .a and .ld != null and .ld > 0 and .sma != null))); .sma >= 0.90), anchors_TL: arm($TL | map(select(.a >= 0.96))), anchors_UL: arm($UL | map(select(.a >= 0.96))), live_TL_no96: sp(($TL | map(select(0.96 > .a and .ld != null and 0 >= .ld))); .sml >= 0.90), dup: {tl: ($TL|length), ul: ($UL|length), max_reuse: ($TL | group_by(.d + .tk + .sd) | map(length) | max), reuse_miss: (($TL | group_by(.d + .tk + .sd) | map(select(.[0].y == 0) | length) | add) / ($TL | group_by(.d + .tk + .sd) | map(select(.[0].y == 0)) | length) * 10 | round / 10), reuse_hit: (($TL | group_by(.d + .tk + .sd) | map(select(.[0].y == 1) | length) | add) / ($TL | group_by(.d + .tk + .sd) | map(select(.[0].y == 1)) | length) * 10 | round / 10)}}' /workspace/master-betting/research/claude_architect/reports/CLA-889_scripts/x2.jsonl > /workspace/master-betting/research/claude_architect/reports/CLA-889_scripts/b8_prot_decomp.json
```

## Desk-check notes (read before quoting a cell)

- **C1. "First placement" falls back to file order when `Tc` is null.** Every unique-leg pass uses `sort_by(.Tc // 9999999999999) | .[0]`. `Tc` is null on all placements of any leg without a standard-series quote path (every NFL leg, every game-line booster, about 57% of NHL NO rows, about 22% of NBA prop rows). For those legs the row kept is the first in `l765` file order, which may not be the earliest placement, so its ask, bid and phase can come from a later placement. Fix: sort by the repaired lead instead, `sort_by(0 - (.ld // -999999))`. Exposed: `b2_phase.json` (all `UL*` cells, most of all NFL, booster and NHL rows), the `pmid` arms of `a1_split.jsonl`, `b1_pooled.json`, `b6_band_width.json`, the non-`*PROT` arms of `b7_rules.json` and `b3_steam_news.json`. Not exposed: every `sma`/`sml` arm (those legs have a path), `b5_tickets.json`, the `TL` rows.
- **C2. The ask filter and the de-dup are applied in different orders.** `a1` and `b8` filter ask ≥ 0.90 and then de-dup (first placement *at 0.90+*); `b1` and `b7` de-dup and then filter (the leg's first placement must itself be 0.90+); `b2` filters at 0.85, de-dups, then filters at 0.90. Counts for the same nominal cell therefore differ slightly: NBA `*PROT` pregame unique at 0.90+ is 309 in `a1` and 298 in `b2`; the `*PROT` 90–95¢ as-of cell is 131 legs in `b8` (s5) and 122 in `b7` (`prot_twin`). State the definition next to each count.
- **C3. Holdout guard is on the slate date, not the ticker date token.** `x2` keeps rows with `d < "2026-12-27"`. `legs_all.jsonl` is known to carry a few rows whose slate date is before Dec 27 but whose ticker is dated Dec 27 or later. `l765` was not re-checked for that here. One-line check: count `x2` rows whose `game` token starts with `26DEC27` or later; the expected answer is 0.
- **C4. Degenerate z values.** The game-clustered sandwich collapses in all-hit cells and in cells with fewer than about 10 games. Values such as 38, 58, 94 or 134 in `a3`, `b2`, `b3` and `b6` are not test statistics. The NBA `*PROT` first-20-minute cells rest on 4–5 games.
- **C5. Anchors.** `b8` reports 154 of 154 ticket-legs and 45 of 45 unique anchors (ask ≥ 0.96) because it requires a standard-twin mid. Without that requirement `b2` (`nba_band`, `96p` rows) has 81 unique anchors, all hits (64 pregame, 16 in play, 1 unknown phase).
- **C6. In-play rows have no true as-of quote.** `paths.jsonl` holds pre-tip quotes only, so for `ld ≤ 0` the `sma` is the last pre-tip mid. Only the `_pre` arms are as-of in the strict sense.
- **C7. `mv` can post-date the placement.** `j875g.mv` comes from one pre-game snapshot per slate; CLA-875 (T3b) found only 349 of 637 legs were placed after it. The `b3` and `b7` line-state cells are descriptive, not a known-at-placement test.
- **C8. Two tip sources.** `Tc` subtracts `lead2` (measured to the schedule tip in `legs873`) from the tracker tip. On NBA the two agree; other sports were not checked, so `sage` can be off by a few minutes there.
- **C9. Nine one-sided books.** `b6` `by_pmid_c` has a `k = 50` row (9 legs, one game, bid near 8¢, all hits). They sit in the fail arm of every `pmid` gate.

## Golden values

| Check | Value |
|---|---|
| `b1` pooled NBA pregame unique, ask ≥ 0.90, as-of standard mid | keep 623 at 93.6% vs drop 227 at 86.3%; gap 7.2 pp; z 3.03 |
| `b1` same set, placer mid | keep 927 at 93.5% vs drop 305 at 86.9%; gap 6.6 pp; z 3.08 |
| `b1` same set, last pre-tip standard mid | keep 696 at 93.2% vs drop 253 at 86.2%; gap 7.1 pp; z 2.97 |
| `b1` halves, placer mid | H1 (Dec 3–18) gap 7.2 (z 2.40); H2 (Dec 21–26) gap 6.1 (z 1.95) |
| `b1` Brier, ask ≥ 0.85, 1,440 legs | ask 0.0867; placer mid 0.0881; as-of mid 0.0867; last mid 0.0866 |
| `b8` s1 ticket-legs, all | 590 at 91.0% vs 427 at 82.4%; gap 8.6; z 2.46; hit/ask 0.965 vs 0.900 |
| `b8` s2 ticket-legs, anchors removed | 454 at 88.3% vs 409 at 81.7%; gap 6.7; z 1.70 |
| `b8` s3 … and pregame only | 399 at 87.7% vs 367 at 82.8%; gap 4.9; z 1.24 |
| `b8` s4 … and unique legs (last mid) | 108 at 88.9% vs 111 at 85.6%; gap 3.3; z 1.08 |
| `b8` s5 … and as-of mid | 68 at 86.8% vs 63 at 87.3%; gap −0.5; z −0.14; hit/ask 0.928 vs 0.961 |
| `b8` anchors (ask ≥ 0.96, twin-joined) | 154 of 154 ticket-legs; 45 of 45 unique |
| `b8` in-play ticket-legs below 96¢ | 31 at 96.8% vs 37 at 67.6% (z 2.22; 8–9 games) |
| `b7` non-`*PROT` R1 (mid ≥ 0.90) | keep 634 at 93.5% vs drop 194 at 86.6%; gap 6.9; z 2.60 |
| `b7` all R1 / R2 / R3 | 700 at 93.0 vs 250 at 86.8 (z 2.71) / 770 at 92.1 vs 180 at 88.3 (z 1.50) / 599 at 93.3 vs 351 at 88.0 (z 2.42) |
| `b7` `*PROT` 90–95¢, standard twin as-of | keep 66 at 87.9% vs drop 56 at 87.5%; gap 0.4; z 0.10 |
| `b3` YES legs by line state | AGAINST 123 at 80.5% vs ask 90.3 (−9.8, z −2.18); FLAT 233 at 88.4% vs 91.4; TOWARD 122 at 94.3% vs 90.4 |
| `b3` gate × AGAINST | pass 40 at 82.5% (ask 94.2); fail 82 at 79.3% (ask 88.3) |
| `b3` news in flight | 35 at 77.1% vs ask 90.4 (z −1.47) |
| `b5` tickets | 232 tickets; 9,481 legs; 1,374 misses; 1 won; 5.83 expected at asks |
| `b5` sole-cause tickets | mid-fail flag 5; `*PROT` below 96¢ 26; any of four flags 42 |
| NHL lined games | 139 games; total over 9.5 in 14 (T 5.5: 5 of 38; T 6.5: 9 of 101) |
| Clock check (`x1`) | Dec 23: 185 rows off by 480 min; Dec 25: 387 of 387; Dec 26: stored lead null on all 1,162 |

## Other files

- `cla889_live_gate.py`: unexecuted pure-Python shadow gate (`gate_leg`, schema `cla889.gate_leg.v1`) with a `--selftest`.
- `multiple_testing_ledger.jsonl`: looks per family for this pass (about 650) and the cumulative bar.
- `x1.jsonl`: superseded first join (raw `T`); kept only for the clock diagnostic above.

## Corrected ordering (v2) — the build the report quotes

The programs above pick a leg's first placement with `sort_by(.Tc // 9999999999999)`. `Tc` is null for 4,295 rows with no joined quote path, so those legs fell back to file order (2,100 multi-placement legs have differing leads). The v2 passes are the same programs with one change to the sort key:

```
sort_by(if .ld == null then 99999999 else (0 - .ld) end)
```

That is: earliest placement = largest repaired lead, null lead last. `a3`, `b5` and `b8` do not depend on this ordering and were not re-run.

| v2 file | Replaces | Report section |
|---|---|---|
| `a1_split_v2.jsonl` | `a1_split.jsonl` | §3.1 |
| `b1_pooled_v2.json` | `b1_pooled.json` | §3.2, §3.4 Brier (pooled, `*PROT`, NO rows) |
| `b2_phase_v2.json` | `b2_phase.json` | §2 band table, §6 |
| `b37_rules_steam_v2.json` | `b7_rules.json` and the floor × state cells of `b3_steam_news.json` | §3.3, §5 |
| `b6_band_width_v2.json` | `b6_band_width.json` | §3.4 |
| `b3_leftover_v2.json` | remaining cells of `b3_steam_news.json` | §5 |

Golden values, v2 (these supersede the matching first-build rows in the table above):

| Check | Expected |
|---|---|
| `b1` pooled, placer mid | 928 at 93.5% vs 305 at 86.9%; gap 6.6; z 3.10; 87 games (n 1,248) |
| `b1` halves, placer mid | H1 464 at 93.8% vs 148 at 86.5% (7.3, z 2.42); H2 464 at 93.3% vs 157 at 87.3% (6.1, z 1.95) |
| `b7` non-`*PROT` R1 | keep 635 at 93.5% vs drop 193 at 86.5%; gap 7.0; z 2.62 |
| `b7` all R1 / R2 / R3 | 701 vs 249 (6.3, z 2.73) / 772 vs 178 (3.9, z 1.55) / 601 vs 349 (5.4, z 2.45) |
| `b7` `*PROT` 90–95¢ twin | 66 at 87.9% vs 56 at 87.5% (unchanged) |
| `b3` YES legs by line state | AGAINST 123 at 80.5% (−9.8, z −2.18); FLAT 235 at 88.5% (−2.9, z −1.26); TOWARD 122 at 94.3% (+3.8, z 1.55) |
| `b3` news in flight | 38 legs, 8 games, 76.3% vs ask 90.6 (−14.2, z −1.65): the same cell as CLA-875 |
| `b2` NBA `*PROT` YES pre-game | 466 at 87.6% vs 0.911 (z −2.17); ask 90–95¢: 236 at 87.3% vs 0.923 (z −2.04) |
| `b2` NBA boosters pre-game | 84 at 94.0% vs 0.886 (+5.5, z 1.73, 21 games) |
| `b2` NFL `*PROT` YES pre-game | 24 of 33 vs 0.886 |
| `a1` NHL player NO, placer mid | all phases 163 at 93.9% vs 90 at 92.2% (z 0.69); pre-game 146 vs 86 (z 0.52) |

Checks run on `x2.jsonl`:

- Holdout by ticker date token (not slate date): 0 rows with a token after 26DEC26; no non-December tokens; slate date equals the token date on every row. PASS.
- Ask filter before or after the first-placement step gives slightly different counts (`a1`/`b8` filter first; `b1`/`b7` take the first placement at any ask). Both are reported; see the report's caveats.
- The by-half Brier rows in the report's §3.4 are from the first build.
