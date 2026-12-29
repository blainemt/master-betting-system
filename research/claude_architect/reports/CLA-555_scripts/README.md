# CLA-555 scripts: cross-sport transfer of "Current gaps"

Run these from the repo root. Every program below was run inline with `jq` on Dec 28, 2026 (about 2:08 to 2:40 AM PT). `python3` needed approval in this runner, so this folder has no Python. No SQLite database and no results dated Dec 27 or later were opened.

In the programs below, `P` is `research/claude_architect/reports`. Replace `P` with the full path before you run anything.

## Inputs (read-only)

- `P/CLA-264_scripts/panel_cls.jsonl`: tracker legs for NBA, NCAAB and NHL, Dec 3 to 26.
- `P/CLA-057_scripts/dataset_a_dedup.jsonl`: settled combo-leg contracts. This is the NFL and NCAAF source.
- `P/CLA-264_scripts/shadow_fb_dec26_graded.jsonl`: graded Dec 26 football ladders.
- `P/CLA-068_scripts/feat.jsonl`: NHL skater-games, Sept 29 to Dec 22.

## Shared helpers

Paste these at the start of each program.

```
def r4: (.*10000|round/10000);
def cs(f): length as $n | if $n == 0 then {n:0} else (map(.y - f)|add/$n) as $m | (group_by(.g)|map((map(.y - f - $m)|add)|.*.)|add|sqrt/$n) as $se | {n:$n, ng:(map(.g)|unique|length), hit:(map(.y)|add/$n|r4), p:(map(f)|add/$n|r4), gap:($m|r4), z:(if $se > 0 then ($m/$se*100|round/100) else null end)} end;
def bd(f): length as $n | (map((.y - f)*(.y - f) - (.y - .mid)*(.y - .mid))|add/$n) as $m | (group_by(.g)|map((map((.y - f)*(.y - f) - (.y - .mid)*(.y - .mid) - $m)|add)|.*.)|add|sqrt/$n) as $se | {d:($m*100000|round/100000), z:(if $se > 0 then ($m/$se*100|round/100) else null end)};
def j10(f): ((map(f)|add/length) / (map(.y)|add/length)) | pow(.; 10) | .*100|round/100;
```

- `cs` is the game-clustered mean of hit minus anchor.
- `bd` is the game-clustered Brier difference, anchor minus mid.
- `j10` is the 10-leg joint overstatement: (mean anchor ÷ hit rate) to the 10th power.

## Passes

| Pass | Output | Program body (after the helpers) |
|---|---|---|
| T1 fee ROI, tracker | `t1_fee_roi_tracker.json` | `jq -s -c` on panel_cls: `map(select(.qc == "TIGHT" and .a != null and .a >= 0.85 and .a < 0.99)) \| map(. + {band:(if .a < 0.90 then "85_90" elif .a < 0.95 then "90_95" else "95_99" end), per:(if .d <= "2026-12-16" then "A" else "B" end)}) \| group_by([.sp,.band,.per]) \| map({sp:.[0].sp, band:.[0].band, per:.[0].per, vs_ask:cs(.a), vs_mid:(cs(.mid)\|{gap,z}), roi_single:roi})`. Here `roi` is the game-clustered mean of `.y/.a - 1 - 0.07*(1 - .a)` |
| T1b football combo legs | `t1b_football_combo_legs.json` | `jq -s -c` on dataset_a: `map(select(.ask != null and .ask >= 0.85 and .ask < 0.99 and (.sport == "nfl" or .sport == "cfb"))) \| map(. + {g:(.t\|split("-")\|.[1]), a:.ask, prot:(.series\|test("PROT")), per:(if .date <= "2026-12-16" then "A" else "B" end)}) \| group_by(.sport) \| map({sp, all:cs(.a), A, B, prot_yes:(PROT and yes), nonprot, a90, roi})` |
| Football ladders | printed only (see report §3.1) | on shadow_fb_dec26_graded: `map(select(.quote_class == "TIGHT" and .mid != null and .mid >= 0.85 and .mid < 0.99)) \| map(. + {g:.game_key}) \| group_by([.sport,.family]) \| map({sp, fam, v:cs(.mid), vs_ask:(cs(.ask)\|{gap})})` |
| T2 model-90% and anchors | `t2_model90_by_sport.json` | on panel_cls: in-band, `c` and `mid` present, ask 50–99¢; `mn = min(c, mid)`; by `[sp, per]`: `model90` (c ≥ 0.9: `cs(.c)`, `cs(.mid)`, `j10`), `model90_mkt_under` (c ≥ 0.9 and mid < 0.9), `mkt90` (mid ≥ 0.9: `cs(.mid)`, `j10` of mid / ask / c / 0.945, and `bd` of `.a`, `.c`, `.mn`, `0.945`) |
| T2b disagreement bands | `t2b_model_mid_disagreement.json` | on panel_cls: in-band, mid ≥ 0.8; `dz = c - mid`; band `up3` (dz ≥ 0.03), `dn3` (dz ≤ −0.03), `mid` (otherwise); `cs(.mid)` by sport × band, by period, by side, and the count of positive dates |
| T3 walk-forward rows | `t3_wf_blend_rows.jsonl` (15,403 rows) | the program below |
| T3 summary | `t3_wf_blend_summary.json` | `jq -s -c` on the rows: group by sport; `bd(.pb)`, `bd(.c)`, `bd(.pm)`, `bd(.a)`; the same for the c ≥ 0.9 subset and for dates from Dec 17 |
| T4 NHL zero-reach rows | `t4_nhl_pts_zero_reach.jsonl` (2,136 rows) | the program below |
| T4 summary | `t4_nhl_zero_reach_summary.json` | NO side, n20 ≥ 10, mid ≥ 0.8; `z0 = (R20 == 0)`; `cs(.mid)` by band × z0 × period (A on or before Dec 14), by rung × z0, and the date-weighted contrast at 90¢+ with weight `n1*n0/(n1+n0)` |
| Shadow stage | `stage_gap_xsport.jq`, `shadow_gap_xsport_2026-12-26_graded.jsonl` | `jq -c 'select(.d == "2026-12-26") \| <stage body>' P/CLA-264_scripts/panel_cls.jsonl`. The demo run also passed `y: .y` through for grading |

### T3 walk-forward rows

```
jq -s -c 'def cl: (if . < 0.01 then 0.01 elif . > 0.99 then 0.99 else . end); map(select(.c != null and .mid != null and .a != null and .mid >= 0.8 and .a < 0.99 and .qc != "OUT_OF_BAND" and .qc != "NO_BID")) | . as $A | ($A|map(.d)|unique) as $D | [range(5; $D|length) as $i | $D[$i] as $dd | ($A|map(select(.d < $dd))) as $tr | ($tr | group_by(.sp) | map({key:.[0].sp, value:((map((.y - .mid)*(.c - .mid))|add) / ((map((.c - .mid)*(.c - .mid))|add) + 0.5)) | (if . < 0 then 0 elif . > 1 then 1 else . end)}) | from_entries) as $w | ($tr | map(select(.c >= 0.9)) | group_by(.sp) | map({key:.[0].sp, value:((map(.y - .c)|add)/(length + 200))}) | from_entries) as $o | $A[] | select(.d == $dd) | {sp, d, g, sd, y, mid, a, c, w:($w[.sp] // 0), pb:((.mid + ($w[.sp] // 0)*(.c - .mid))|cl), pm:(if .c >= 0.9 then ((.c + ($o[.sp] // 0))|cl) else .c end)}] | .[]' P/CLA-264_scripts/panel_cls.jsonl > P/CLA-555_scripts/t3_wf_blend_rows.jsonl
```

### T4 NHL last-20 rung reach

```
cat P/CLA-068_scripts/feat.jsonl P/CLA-264_scripts/panel_cls.jsonl | jq -n -c 'reduce inputs as $x ({h:{}, legs:[]}; if ($x|has("qc")) then (if $x.sp == "nhl" and $x.mid != null and $x.a != null and $x.d <= "2026-12-23" then .legs += [$x] else . end) else (($x.nm|split(" ")) as $p | (($p[0][0:1]) + ($p[1:]|join("")) | ascii_upcase | gsub("[^A-Z]";"")) as $nk | ([$x.T] + (if $x.T == "LAK" then ["LA"] elif $x.T == "TBL" then ["TB"] elif $x.T == "NJD" then ["NJ"] elif $x.T == "SJS" then ["SJ"] else [] end)) as $ts | reduce $ts[] as $t (.; .h[$t + $nk] += [{d:$x.d, p:$x.y.pts}])) end) | .h as $H | .legs[] | (.l|split(":")|.[0]|split("-")) as $q | ($q[2]|gsub("[0-9]";"")) as $code | ($q[3]|tonumber) as $k | .d as $D | ($H[$code]) as $hist | (if $hist then ($hist|map(select(.d < $D))|sort_by(.d)|.[-20:]|map(.p)) else [] end) as $l | {d, g, sd, y, a, mid, c, k:$k, code:$code, matched:($hist != null), n20:($l|length), M20:($l|max), R20:($l|map(select(. >= $k))|length)}' > P/CLA-555_scripts/t4_nhl_pts_zero_reach.jsonl
```

The join key is the Kalshi player code with its digits removed (team + first initial + surname). It matched 2,136 of 2,136 legs, and 2,090 of those have 10 or more prior games.

## Golden values

Use these to check a re-run.

- T1, NBA 90–95¢, period A: n 1,531, gap −0.0105, ROI −0.017.
- T2, NCAAB model-90%, period B: n 1,579, gap vs model −0.0377 (z −3.67), j10 1.50.
- T3, NCAAB: fitted weight w = 0 on every date; model-alone ΔBrier +0.00551 (z 6.46). NBA: blend −0.00001 (z −0.16).
- T4, 90¢+ zero-reach: n 80, hit 0.8625, mid 0.9223, z −1.63. Contrast −7.88 pp (SE 4.88), 5 of 14 dates positive.
- Dec 26 stage: 432 NBA rows with `kalshi_leg_ok`, hit 0.907 against a mean mid of 0.906.
