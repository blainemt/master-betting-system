# CLA-497 scripts: follow-through on the CLA-446 MLB-03 post-mortem

Report: `../cla-497_failure_mode_and_post_mortem_review_follow_through_on_report.md`.

Run on 2026-12-27, 11:43 PM to about midnight PT, from the repo root, with inline single-quoted `jq` (`python3` needed approval and was not used). No SQLite database opened. Every path is absolute in the commands as run; they are shortened here:

- `S352` = `research/claude_architect/reports/CLA-352_scripts`
- `S446` = `research/claude_architect/reports/CLA-446_scripts`
- `S121` = `research/claude_architect/reports/CLA-121_scripts`
- `S063` = `research/claude_architect/reports/CLA-063_scripts`
- `S046` = `research/claude_architect/reports/CLA-046_scripts`
- `S167` = `research/claude_architect/reports/CLA-167_scripts`
- `RAW` = `research/freebuff_runs/fbq530_work/raw`

## Files

| File | Rows | What |
|---|---:|---|
| `g497_rescued_ath.jsonl` | 124 | 2025 Athletics games (62 at Sutter Health Park, 62 away), 2025-03-27 to 08-16, in `g352.jsonl` format, plus `home`, `away`, `src = "rescue497"`. M0 tail probabilities use the CLA-121 fold-2025 M0 coefficients (fit on 2023–2024 only). |

Concatenate it with `S352/g352.jsonl` to get the fixed panel (2025: 1,773 games, against 1,649).

## Root cause (pass 0)

`S046/sbr_games.jsonl` holds 76 Athletics home games and 79 Athletics away games for 2025, but every one has `gt = "Unknown"`. The CLA-046 clean step (`select(.gt=="R" …)`) drops them. The same thing happens to 154 games in 2021, 75 of them Cleveland home games (the rename year). SBR gives a team's games game type "Unknown" in any season when the team's identity changes. The 2025 end date (08-16) belongs to the SBR scrape and applies to every team. It cannot be fixed from disk.

```
jq -c -s 'group_by(.d[0:4]) | map({y:.[0].d[0:4], unk:(map(select(.gt=="Unknown"))|length), unk_ath:(map(select(.gt=="Unknown" and (.h=="ATH" or .a=="ATH")))|length), r:(map(select(.gt=="R"))|length)})' S046/sbr_games.jsonl
```

## Pass 1: wind-parse parity with g352 (6,352 of 6,352 joined; 15 differ, all because g352 sets wo = 0 under a roof, which the rescue copies)

```
cat S352/g352.jsonl S063/games_pp.jsonl | jq -c -n 'def pw: (.wind // "") as $w | (($w | capture("^(?<m>[0-9]+) mph") | .m | tonumber) // 0) as $m | (($w | split(", ") | .[1]) // "") as $l | {ws:$m, wo:(if ($l|startswith("Out To")) then $m elif ($l|startswith("In From")) then (0 - $m) else 0 end), roof:(.cond == "Dome" or .cond == "Roof Closed"), T:(.temp|tonumber? // null), tot:(.hs + .as)}; reduce inputs as $r ({g:{}, n:0, bad:0, ex:[]}; if ($r|has("wc")) then .g[$r.pk|tostring] = $r elif .g[$r.pk|tostring] then (.g[$r.pk|tostring]) as $a | ($r|pw) as $b | .n += 1 | (if ($a.wo != $b.wo or $a.roof != $b.roof or $a.T != $b.T or $a.ws != $b.ws or $a.tot != $b.tot) then .bad += 1 | .ex += [[$a.pk,$a.wo,$b.wo,$a.roof,$b.roof,$a.T,$b.T,$a.tot,$b.tot]] else . end) else . end) | {n, bad, ex:.ex[0:8]}'
```

## Pass 2: rescue (writes `g497_rescued_ath.jsonl`; 124 of 125 schedule games through 08-16 joined)

Key = date | home code | home runs | away runs. SBR codes are mapped CHW→CWS and WAS→WSH. The CLA-046 `bad` filter is applied unchanged, and the game-type filter is replaced by the Stats API schedule.

```
cat S121/wf_ceiling.json S121/wf_floor.json RAW/teams.json S063/games_pp.jsonl S046/sbr_games.jsonl S167/wx.jsonl | jq -c -n 'def sg: 1/(1 + ((0 - .)|exp)); def bad: (.rl != null and ((.rl|fabs) != 1.5)) or (.mlc != null and .mlo != null and (((.mlc - .mlo)|fabs) > 0.12)) or (.tl != null and .tol != null and (((.tl - .tol)|fabs) >= 2)) or (.tl != null and (.tl < 5 or .tl > 14.5)); {"CHW":"CWS","WAS":"WSH"} as $M | (reduce inputs as $r ({CC:{}, CF:{}, T:{}, S:[], O:{}, V:{}}; if ($r|has("coef")) then (if ($r|has("preds")) then .CC = ($r.coef|map(select(.m=="M0"))|map({key:(.f|tostring), value:.b})|from_entries) else .CF = ($r.coef|map(select(.m=="M0"))|map({key:(.f|tostring), value:.b})|from_entries) end) elif ($r|has("teams")) then .T = ($r.teams | map({key:(.id|tostring), value:.abbreviation}) | from_entries) elif ($r|has("hid")) then (if $r.y == 2025 and ($r.hid == 133 or $r.aid == 133) then .S += [$r] else . end) elif ($r|has("tb")) then (if ($r.d >= "2025-01-01" and $r.gt == "Unknown" and ($r.h == "ATH" or $r.a == "ATH") and ($r.st|startswith("Final")) and $r.mlc != null and $r.mlo != null and $r.rl != null and $r.rlp != null and $r.tl != null and $r.tol != null and $r.tp != null and ($r|bad|not)) then .O["\($r.d)|\($M[$r.h] // $r.h)|\($r.hs)|\($r.as)"] = $r else . end) elif ($r|has("wd")) then .V[$r.pk|tostring] = $r.vn else . end)) as $Z | $Z.CC["2025"] as $bc | $Z.CF["2025"] as $bf | $Z.S[] | . as $g | ($Z.T[.hid|tostring]) as $h | $Z.O["\(.d)|\($h)|\(.hs)|\(.as)"] as $s | select($s != null) | (.wind // "") as $w | (($w | capture("^(?<m>[0-9]+) mph") | .m | tonumber) // 0) as $m | (($w | split(", ") | .[1]) // "") as $l | (.cond == "Dome" or .cond == "Roof Closed") as $roof | (if $roof then 0 elif ($l|startswith("Out To")) then $m elif ($l|startswith("In From")) then (0 - $m) else 0 end) as $wo | (if ($s.tl - ($s.tl|floor)) > 0.25 then 1 else 0 end) as $half | {pk, y, d, v, vn:$Z.V[.pk|tostring], roof:$roof, T:(.temp|tonumber? // null), ws:$m, wo:$wo, dh, tl:$s.tl, tp:$s.tp, tot:(.hs + .as), rh:.hs, ra:.as, half:$half, wc:(if $roof then "roof" elif $wo >= 10 then "out10" elif $wo <= (0 - 10) then "in10" elif $wo > 0 then "out_lt10" elif $wo < 0 then "in_lt10" else "calm_cross" end), pc:[range(6;10) as $k | ($bc[$k-6] + $bc[4]*($s.tl - 8.5) + $bc[5]*$half + $bc[6]*(($s.tp - 0.5)*10)) | sg], pf:[range(5;8) as $k | ($bf[$k-5] + $bf[3]*($s.tl - 8.5) + $bf[4]*$half + $bf[5]*(($s.tp - 0.5)*10)) | sg], home:$h, away:$Z.T[.aid|tostring], src:"rescue497"}' > CLA-497_scripts/g497_rescued_ath.jsonl
```

## Pass 3: flag tables by season on the fixed panel (2024 rows reproduce CLA-446 §3.1 exactly)

`legs`: ceiling Ck = NO Over floor(close + k) + 0.5, hit when tot <= floor(tl + k), q = 1 − pc[k − 6]. Floor Fk = YES Over floor(close − k) + 0.5, hit when tot > floor(tl − k), q = 1 − pf[k − 5]. z is date-clustered on realised residuals.

```
cat S352/g352.jsonl CLA-497_scripts/g497_rescued_ath.jsonl | jq -c -s 'def bay: (.vn == "Oracle Park" or .vn == "Oakland Coliseum"); def fl($n): if $n == "out10" then .wc == "out10" elif $n == "anyout" then (.roof|not) and .wo > 0 elif $n == "out10_nonbay" then .wc == "out10" and (bay|not) elif $n == "bay" then bay elif $n == "roof" then .roof elif $n == "hot" then (.roof|not) and (.T // 0) >= 85 elif $n == "coors" then .vn == "Coors Field" elif $n == "wrigley" then .vn == "Wrigley Field" elif $n == "sutter" then .vn == "Sutter Health Park" elif $n == "in10" then .wc == "in10" elif $n == "ath_any" then .src == "rescue497" else false end; def legs: . as $g | [ (7,8,9) as $k | {c:"C\($k)", h:(if $g.tot <= (($g.tl + $k)|floor) then 1 else 0 end), q:(1 - $g.pc[$k-6])} ] + [ (5,6) as $k | {c:"F\($k)", h:(if $g.tot > (($g.tl - $k)|floor) then 1 else 0 end), q:(1 - $g.pf[$k-5])} ]; def cz: (map(.h - .q)|add) as $s | (group_by(.d) | map((map(.h - .q)|add) as $x | $x*$x) | add) as $v | if $v > 0 then $s / ($v|sqrt) else null end; def r2: (. * 100 | round / 100); [.[] | select(.y >= 2024 and .pc != null) | . as $g | legs[] | . + {d:$g.d, y:$g.y, g:$g}] as $L | [ {r:"C7 out10",c:"C7",f:"out10"},{r:"C8 out10",c:"C8",f:"out10"},{r:"C9 out10",c:"C9",f:"out10"},{r:"C8 anyout",c:"C8",f:"anyout"},{r:"C8 out10 nonbay",c:"C8",f:"out10_nonbay"},{r:"C8 bay",c:"C8",f:"bay"},{r:"C8 roof",c:"C8",f:"roof"},{r:"C8 hot",c:"C8",f:"hot"},{r:"C8 coors",c:"C8",f:"coors"},{r:"C8 wrigley",c:"C8",f:"wrigley"},{r:"C7 sutter",c:"C7",f:"sutter"},{r:"C8 sutter",c:"C8",f:"sutter"},{r:"C9 sutter",c:"C9",f:"sutter"},{r:"F5 sutter",c:"F5",f:"sutter"},{r:"F6 sutter",c:"F6",f:"sutter"},{r:"C8 ath_any",c:"C8",f:"ath_any"},{r:"F6 ath_any",c:"F6",f:"ath_any"},{r:"F6 in10",c:"F6",f:"in10"},{r:"F5 in10",c:"F5",f:"in10"},{r:"F6 hot",c:"F6",f:"hot"},{r:"F6 coors",c:"F6",f:"coors"},{r:"F6 wrigley",c:"F6",f:"wrigley"} ] | map(. as $R | ($L | map(select(.c == $R.c))) as $C | [2024, 2025] | map(. as $y | ($C | map(select(.y == $y and (.g|fl($R.f))))) as $F | ($C | map(select(.y == $y and ((.g|fl($R.f))|not)))) as $U | {y:$y, n:($F|length), hit:(if ($F|length) > 0 then ($F|map(.h)|add/length*100|r2) else null end), q:(if ($F|length) > 0 then ($F|map(.q)|add/length*100|r2) else null end), z:(if ($F|length) > 0 then ($F|cz|r2) else null end), un:($U|length), uhit:($U|map(.h)|add/length*100|r2), uq:($U|map(.q)|add/length*100|r2)}) | {r:$R.r, s:.}) | .[]'
```

## Pass 4: walk-forward of the six rules 2024 switched on (CLA-446 §3.2), g352 alone against the fixed panel

```
cat S352/g352.jsonl CLA-497_scripts/g497_rescued_ath.jsonl | jq -c -s 'def bay: (.vn == "Oracle Park" or .vn == "Oakland Coliseum"); def fl($n): if $n == "out10" then .wc == "out10" elif $n == "bay" then bay elif $n == "roof" then .roof elif $n == "hot" then (.roof|not) and (.T // 0) >= 85 elif $n == "coors" then .vn == "Coors Field" elif $n == "wrigley" then .vn == "Wrigley Field" else false end; def legs: . as $g | [ (7,8,9) as $k | {c:"C\($k)", h:(if $g.tot <= (($g.tl + $k)|floor) then 1 else 0 end), q:(1 - $g.pc[$k-6])} ] + [ (5,6) as $k | {c:"F\($k)", h:(if $g.tot > (($g.tl - $k)|floor) then 1 else 0 end), q:(1 - $g.pf[$k-5])} ]; def r2: (. * 100 | round / 100); def run($P): [ $P[] | . as $g | legs[] | . + {y:$g.y, g:$g} ] as $L | [ {c:"C7",f:"out10"},{c:"C8",f:"bay"},{c:"C8",f:"roof"},{c:"C8",f:"hot"},{c:"F6",f:"coors"},{c:"F6",f:"wrigley"} ] | map(. as $R | ($L | map(select(.c == $R.c and .y == 2025))) as $C | ($C | map(select(.g|fl($R.f)))) as $F | ($C | map(select((.g|fl($R.f))|not))) as $U | (($U|map(.h)|add/length) - ($F|map(.h)|add/length)) as $gap | {r:($R.c + " " + $R.f), n:($F|length), net:(($F|length) * $gap | r2)}) | {rules:., total:(map(.net)|add|r2), nflag:(map(.n)|add)}; [.[] | select(.y >= 2024 and .pc != null)] as $all | {g352_only:run($all | map(select(.src == null))), extended:run($all)}'
```

## Pass 5: Sutter cells against a close-band-matched control (2025)

Bands are tl <= 7.5, 8–8.5, 9–9.5, >= 10. The control is the non-Sutter legs of the same class, re-weighted to Sutter's band mix.

```
cat S352/g352.jsonl CLA-497_scripts/g497_rescued_ath.jsonl | jq -c -s 'def legs: . as $g | [ (7,8,9) as $k | {c:"C\($k)", h:(if $g.tot <= (($g.tl + $k)|floor) then 1 else 0 end), q:(1 - $g.pc[$k-6])} ] + [ (5,6) as $k | {c:"F\($k)", h:(if $g.tot > (($g.tl - $k)|floor) then 1 else 0 end), q:(1 - $g.pf[$k-5])} ]; def r2: (. * 100 | round / 100); def band: if .tl <= 7.5 then "a<=7.5" elif .tl <= 8.5 then "b8-8.5" elif .tl <= 9.5 then "c9-9.5" else "d>=10" end; [.[] | select(.y == 2025 and .pc != null) | . as $g | legs[] | . + {g:$g, b:($g|band), sut:($g.vn == "Sutter Health Park"), o10:($g.wc == "out10")}] as $L | [ "C7","C8","C9","F5","F6" ] | map(. as $c | ($L | map(select(.c == $c))) as $C | ($C|map(select(.sut))) as $S | {c:$c, sut:{n:($S|length), hit:($S|map(.h)|add/length*100|r2), q:($S|map(.q)|add/length*100|r2), zind:((($S|map(.h - .q)|add)) / (($S|map(.q*(1-.q))|add)|sqrt) | r2), miss:($S|map(1 - .h)|add)}, sut_bands:($S|group_by(.b)|map([.[0].b, length])), ctrl_bandmatched:( ($S|group_by(.b)|map({b:.[0].b, w:length})) as $W | ($W | map(. as $w | ($C | map(select((.sut|not) and .b == $w.b))) as $K | {w:$w.w, hit:($K|map(.h)|add/length), q:($K|map(.q)|add/length), n:($K|length)}) ) as $X | {hit:(($X|map(.w*.hit)|add)/($X|map(.w)|add)*100|r2), q:(($X|map(.w*.q)|add)/($X|map(.w)|add)*100|r2), n:($X|map(.n)|add)}), sut_out10:(($S|map(select(.o10))) as $O | {n:($O|length), hit:(if ($O|length)>0 then ($O|map(.h)|add/length*100|r2) else null end), q:(if ($O|length)>0 then ($O|map(.q)|add/length*100|r2) else null end)})}) | .[]'
```

## Pass 6: hit against M0 by close band and season (same `legs`, grouped by [class, band], then season)

```
cat S352/g352.jsonl CLA-497_scripts/g497_rescued_ath.jsonl | jq -c -s 'def legs: . as $g | [ (7,8,9) as $k | {c:"C\($k)", h:(if $g.tot <= (($g.tl + $k)|floor) then 1 else 0 end), q:(1 - $g.pc[$k-6])} ] + [ (5,6) as $k | {c:"F\($k)", h:(if $g.tot > (($g.tl - $k)|floor) then 1 else 0 end), q:(1 - $g.pf[$k-5])} ]; def r2: (. * 100 | round / 100); def band: if .tl <= 7.5 then "a<=7.5" elif .tl <= 8.5 then "b8-8.5" elif .tl <= 9.5 then "c9-9.5" else "d>=10" end; def cz: (map(.h - .q)|add) as $s | (group_by(.d) | map((map(.h - .q)|add) as $x | $x*$x) | add) as $v | if $v > 0 then $s / ($v|sqrt) else null end; [.[] | select(.y >= 2024 and .pc != null) | . as $g | legs[] | . + {y:$g.y, d:$g.d, b:($g|band)}] | group_by([.c, .b]) | map({c:.[0].c, b:.[0].b, s:(group_by(.y)|map({y:.[0].y, n:length, hit:(map(.h)|add/length*100|r2), q:(map(.q)|add/length*100|r2), z:(cz|r2)}))}) | .[]'
```

## Pass 7: pooled 2024–2025 two-sided counts on the fixed panel (ceilings only)

```
cat S352/g352.jsonl CLA-497_scripts/g497_rescued_ath.jsonl | jq -c -s 'def bay: (.vn == "Oracle Park" or .vn == "Oakland Coliseum"); def fl($n): if $n == "out10" then .wc == "out10" elif $n == "out10_nonbay_nonsut" then .wc == "out10" and (bay|not) and .vn != "Sutter Health Park" elif $n == "hot" then (.roof|not) and (.T // 0) >= 85 elif $n == "sutter" then .vn == "Sutter Health Park" else false end; def legs: . as $g | [ (7,8,9) as $k | {c:"C\($k)", h:(if $g.tot <= (($g.tl + $k)|floor) then 1 else 0 end), q:(1 - $g.pc[$k-6])} ]; def r2: (. * 100 | round / 100); [.[] | select(.y >= 2024 and .pc != null) | . as $g | legs[] | . + {g:$g, y:$g.y, d:$g.d}] as $L | [ ["C7","out10"],["C8","out10"],["C9","out10"],["C8","out10_nonbay_nonsut"],["C8","hot"],["C8","sutter"],["C9","sutter"] ] | map(. as $R | ($L | map(select(.c == $R[0]))) as $C | ($C | map(select(.g|fl($R[1])))) as $F | ($C | map(select((.g|fl($R[1]))|not))) as $U | ($U|map(.h)|add/length) as $uh | {r:($R[0] + " " + $R[1]), n:($F|length), hit:($F|map(.h)|add/length*100|r2), q:($F|map(.q)|add/length*100|r2), avoided:($F|map(1 - .h)|add), passed:($F|map(.h)|add), net_vs_repl:(($F|length) * ($uh - ($F|map(.h)|add/length)) | r2), per1000:((($F|length) * ($uh - ($F|map(.h)|add/length))) / ($C|length) * 1000 | r2), z_date:((($F|map(.h - .q)|add)) / (($F | group_by(.d) | map((map(.h - .q)|add) as $x | $x*$x) | add)|sqrt) | r2), z_ind:((($F|map(.h - .q)|add)) / (($F|map(.q*(1-.q))|add)|sqrt) | r2)}) | .[]'
```

## Pass 8: Panel K split-half checks on the CLA-446 cells (H1 = before 2026-07-01)

```
jq -c -s 'def cls: if .yes_ask_pre >= 0.9 then "F90" elif (1 - .yes_bid_pre) >= 0.9 then "C90" elif .yes_ask_pre >= 0.85 then "F85" elif (1 - .yes_bid_pre) >= 0.85 then "C85" elif .rung >= 8 then "RT" else "x" end; def r2: (. * 100 | round / 100); def summ(r): (r|length) as $n | if $n == 0 then null else {n:$n, g:(r|map(.game_pk)|unique|length), hit:((r|map(.h)|add)/$n*100|r2), mid:((r|map(.p)|add)/$n*100|r2), zn:(((r|map(.h - .p)|add) / ((r|map(.p*(1 - .p))|add)|sqrt))|r2), zg:(((r|map(.h - .p)|add) / (((r|group_by(.game_pk)|map((map(.h - .p)|add) as $s | $s*$s)|add)|sqrt) + 0.000001))|r2)} end; [.[] | select(.ok) | cls as $c | select($c != "x") | (if ($c|startswith("C")) then {h:(1 - .y), p:(1 - .mid)} else {h:.y, p:.mid} end) + {c:$c, game_pk, home, half:(if .date < "2026-07-01" then "H1" else "H2" end), m:.date[0:7]}] as $R | {cells:[["RT","ATH"],["F85","ATH"],["C90","ATH"],["F90","COL"],["C90","COL"],["C90","ALL"],["F90","ALL"],["RT","ALL"]] | map(. as $q | [$R[] | select(.c == $q[0] and ($q[1] == "ALL" or .home == $q[1]))] as $S | {cell:$q, H1:summ([$S[]|select(.half=="H1")]), H2:summ([$S[]|select(.half=="H2")])}), c90_month:([$R[]|select(.c=="C90")] | group_by(.m) | map({m:.[0].m, n:length, ex:(((map(.h - .p)|add)/length)*100|r2)}))}' S446/k_park_2026.jsonl
```

## Pass 9: select-on-H1, score-on-H2 across all park × class cells (n >= 10 in both halves; 144 cells)

```
jq -c -s 'def cls: if .yes_ask_pre >= 0.9 then "F90" elif (1 - .yes_bid_pre) >= 0.9 then "C90" elif .yes_ask_pre >= 0.85 then "F85" elif (1 - .yes_bid_pre) >= 0.85 then "C85" elif .rung >= 8 then "RT" else "x" end; def r3: (. * 1000 | round / 1000); [.[] | select(.ok) | cls as $c | select($c != "x") | (if ($c|startswith("C")) then {h:(1 - .y), p:(1 - .mid)} else {h:.y, p:.mid} end) + {c:$c, home, half:(if .date < "2026-07-01" then "H1" else "H2" end)}] as $R | ($R | group_by([.c, .home]) | map(. as $S | {c:$S[0].c, home:$S[0].home, h1:([$S[]|select(.half=="H1")] | {n:length, ex:(if length > 0 then (map(.h - .p)|add)/length else 0 end), zn:(if length > 0 then (map(.h - .p)|add)/((map(.p*(1-.p))|add)|sqrt) else 0 end)}), h2:([$S[]|select(.half=="H2")] | {n:length, ex:(if length > 0 then (map(.h - .p)|add)/length else 0 end), zn:(if length > 0 then (map(.h - .p)|add)/((map(.p*(1-.p))|add)|sqrt) else 0 end)})}) | map(select(.h1.n >= 10 and .h2.n >= 10))) as $C | ($C|length) as $N | {cells:$N, sel_h1_z15:($C | map(select((.h1.zn|fabs) >= 1.5)) | {n:length, same_sign:(map(select((.h1.ex * .h2.ex) > 0))|length), mean_signed_h2_ex_pts:((map((if .h1.ex > 0 then 1 else -1 end) * .h2.ex)|add)/length*100|r3), mean_signed_h2_z:((map((if .h1.ex > 0 then 1 else -1 end) * .h2.zn)|add)/length|r3), list:map([.c,.home,(.h1.ex*100|r3),(.h2.ex*100|r3),(.h2.zn|r3)])}), all_same_sign:($C|map(select((.h1.ex * .h2.ex) > 0))|length), corr_z:(($C|map(.h1.zn)) as $a | ($C|map(.h2.zn)) as $b | ($a|add/length) as $ma | ($b|add/length) as $mb | ([range(0;$N)] | map(($a[.]-$ma)*($b[.]-$mb))|add) / ((([range(0;$N)]|map(($a[.]-$ma)*($a[.]-$ma))|add) * ([range(0;$N)]|map(($b[.]-$mb)*($b[.]-$mb))|add))|sqrt) | r3)}' S446/k_park_2026.jsonl
```

## Pass 10: closing-line coverage lint by team-season (the proposed guard, run on `sbr_clean`)

Schedule games through each season's last SBR date are counted against games in `sbr_clean`, per team. SBR codes are mapped CHW→CWS, WAS→WSH, ARI→AZ, OAK→ATH. The first run omitted ARI and OAK and falsely flagged 2023 AZ and ATH at 0%, which shows that the lint needs its own code map test.

```
cat RAW/teams.json S063/games_pp.jsonl S046/sbr_clean.jsonl | jq -c -n '{"CHW":"CWS","WAS":"WSH","ARI":"AZ","OAK":"ATH"} as $M | (reduce inputs as $r ({T:{}, S:[], C:[]}; if ($r|has("teams")) then .T = ($r.teams | map({key:(.id|tostring), value:.abbreviation}) | from_entries) elif ($r|has("hid")) then .S += [$r] elif ($r|has("tb")) then .C += [$r] else . end)) as $Z | ($Z.C | group_by(.s) | map({key:.[0].s, value:(map(.d)|max)}) | from_entries) as $E | [$Z.S[] | select(.d <= ($E[.y|tostring] // "0")) | ($Z.T[.hid|tostring]) as $h | ($Z.T[.aid|tostring]) as $a | {y:.y, t:$h}, {y:.y, t:$a}] as $SC | [$Z.C[] | select(.s >= "2023") | {y:(.s|tonumber), t:($M[.h] // .h)}, {y:(.s|tonumber), t:($M[.a] // .a)}] as $CC | ($CC | group_by([.y, .t]) | map({key:"\(.[0].y)|\(.[0].t)", value:length}) | from_entries) as $cn | $SC | group_by([.y, .t]) | map({y:.[0].y, t:.[0].t, sched:length, close:($cn["\(.[0].y)|\(.[0].t)"] // 0)} | . + {cov:((.close / .sched) * 1000 | round / 1000)}) | group_by(.y) | map({y:.[0].y, end:$E[.[0].y|tostring], teams:length, median_cov:(map(.cov)|sort|.[length/2|floor]), min3:(sort_by(.cov)|.[0:3]|map([.t,.close,.sched,.cov])), flagged:map(select(.cov < 0.9))|map([.t,.close,.sched,.cov])})'
```

## Pass 11: what the run-line filter drops (2023–2025 regular season)

```
jq -c -s 'map(select(.d >= "2023-03-30" and .gt == "R" and (.st|startswith("Final")) and .rl != null and ((.rl|fabs) != 1.5) and .tl != null)) | {n:length, by_home:(group_by(.h)|map([.[0].h,length])|sort_by(-.[1])|.[0:5]), rl_vals:(group_by(.rl)|map([.[0].rl,length])), mean_tl:(map(.tl)|add/length), mean_tot:(map(.hs + .as)|add/length), col:(map(select(.h=="COL"))|{n:length, tl:(map(.tl)|add/length), tot:(map(.hs + .as)|add/length)})}' S046/sbr_games.jsonl
```
