# CLA-400 scripts: follow-through on CLA-369

Every number in the report comes from the inline jq programs below. They were run from the repository root on 2026-12-27 between 9:12 and 9:20 PM PT. Python was refused in this runner, so nothing here is executed Python. No new data extracts were written. No result for a game on Dec 27 or later was read. Every program filters to `d`/`slate`/`date` on or before 2026-12-26, or reads files that end on Dec 26.

| Input | Rows used | Built by |
|---|---|---|
| `research/claude_architect/reports/CLA-274_scripts/panel_trk26.jsonl` | 26,977 graded tracked legs, Dec 3–26 (NBA, NCAAB, NHL); fields `d g sp fam sd a b m c y` | CLA-274 |
| `research/claude_architect/reports/CLA-268_scripts/stage1_legs_panel.jsonl` | 34,514 legs (34,125 graded), Dec 3–26. Has player (`unit`), ladder (`ladder`), stat and game keys. Q4–Q7 use only `PROP_CEILING_NO` (NBA 10,397; NHL 2,626) | CLA-268 |
| `research/claude_architect/reports/CLA-359_scripts/placed_legs_d26.jsonl` | Unique placed legs; Q2 uses December `*PROT` YES legs with an ask (776) | CLA-359 |
| `research/claude_architect/reports/CLA-181_scripts/fills_sp.jsonl` | 223 December combo fills: `P` fill price, `A` product of asks, `F` = 1/A, `prot`, `nsp`, `won` | CLA-181 |
| `research/claude_architect/reports/CLA-274_scripts/dabble_gap_legs_graded.jsonl` | Graded Dabble slip legs, 39 slates | CLA-274 |

Windows: train is on or before Dec 16, test is Dec 17–25, holdout is Dec 26. Standard errors are **game-clustered**: residuals are summed within a game, then squared. CLA-369 clustered by date.

## Q1: Admission bands and quote width, game-clustered (report tables 2.1 and 2.2)

```
jq -s -c 'def W: if .d <= "2026-12-16" then "1train" elif .d <= "2026-12-25" then "2test" else "3hold" end; def band(p): if p >= 0.95 then "95+" elif p >= 0.90 then "90-95" elif p >= 0.85 then "85-90" else "lt85" end; def st: (length) as $n | (map(.y)|add/$n) as $h | (map(.p)|add/$n) as $pm | (group_by(.g) | map((map(.y - .p)|add) - (length*($h - $pm)))) as $res | ((($res|map(.*.)|add)|sqrt)/$n) as $se | {n:$n, games:(group_by(.g)|length), hit:($h*1000|round/10), p:($pm*1000|round/10), gap:(($h-$pm)*1000|round/10), se_g:($se*1000|round/10), z:(if $se>0 then (($h-$pm)/$se*100|round/100) else null end), brier:(map((.p-.y)*(.p-.y))|add/$n*100000|round/100000)}; map(select(.a != null and .b != null and .b <= .a and .a <= 0.99)) as $L | {bands: ([["ask","mid"][] as $k | $L[] | {g, y, w: W, k: $k, p: (if $k=="ask" then .a else .m end)} | . + {bd: band(.p)} | select(.bd != "lt85")] | group_by([.k,.w,.bd]) | map({k:.[0].k,w:.[0].w,bd:.[0].bd} + st)), width: ([$L[] | select(.a >= 0.85) | ((.a - .b)*100|round) as $wc | {g, y, w: W, wb: (if $wc <= 2 then "le2" elif $wc <= 5 then "3-5" else "6+" end), m, a}] | group_by([.wb,.w]) | map({wb:.[0].wb, w:.[0].w, vs_mid: (map(.p = .m)|st), vs_ask: (map(.p = .a)|st|{gap,se_g,z})}))} | .bands[], .width[]' research/claude_architect/reports/CLA-274_scripts/panel_trk26.jsonl
```
Check values: mid/2test/90-95 n 1,633, gap 0.0, z 0.02. ask/1train/95+ z −2.66. Width 3-5/2test vs mid −1.8 (z −1.61), vs ask −3.5 (z −3.14).

Note: the test-window counts differ from CLA-369's (1,633 against 1,892) because CLA-369's "test" included Dec 26. Here Dec 26 is a separate holdout.

## Q2: `*PROT` YES placed legs, game-clustered, by stat (table 3.1)

```
jq -s -c 'def st: (length) as $n | (map(.y)|add/$n) as $h | (map(.ask)|add/$n) as $pa | (group_by(.gm) | map((map(.y - .ask)|add) - (length*($h - $pa)))) as $res | ((($res|map(.*.)|add)|sqrt)/$n) as $se | {n:$n, games:(map(.gm)|unique|length), dates:(map(.date)|unique|length), hit:($h*1000|round/10), ask:($pa*1000|round/10), gap:(($h-$pa)*1000|round/10), se_g:($se*1000|round/10), z:(if $se>0 then (($h-$pa)/$se*100|round/100) else null end), wins:(map(.y)|add)}; map(select(.date >= "2026-12-01" and .ask != null and .y != null and .ask <= 0.99 and (.series|test("PROT")) and .side == "yes")) | map(. + {stat: (.series|sub("KX(NBA|NFL)";"")|sub("PROT";"")), bd: (if .ask >= 0.96 then "96+" elif .ask >= 0.90 then "90-95" elif .ask >= 0.85 then "85-89" else "lt85" end), early: (.date <= "2026-12-21")}) | {by_band: (group_by(.bd)|map({bd:.[0].bd}+st)), band_win: (group_by([.bd,.early])|map({bd:.[0].bd, early:.[0].early}+st)), stat_85_95: (map(select(.bd=="90-95" or .bd=="85-89"))|group_by([.sport,.stat])|map({sp:.[0].sport, stat:.[0].stat}+st)), stat_96: (map(select(.bd=="96+"))|group_by([.sport,.stat])|map({sp:.[0].sport, stat:.[0].stat, n:length, hit:(map(.y)|add), ask:(map(.ask)|add/length*1000|round/10), dates:(map(.date)|unique)}))} | .by_band[], .band_win[], .stat_85_95[], .stat_96[]' research/claude_architect/reports/CLA-359_scripts/placed_legs_d26.jsonl
```
Check: 90-95 n 286, 42 games, gap −7.4, z −3.20. 96+ hit 92 of 92.

## Q3: RFQ fills: expected wins, fair needed per rung, log fit, Protected split (table 4.1)

```
jq -s -c 'map(select(.F != null and .P != null and .P > 0 and .date >= "2026-12-01")) | map(. + {post: (1/.P), lf: (.F|log), lp: ((1/.P)|log)}) | {n: length, dates: (map(.date)|unique|[.[0], .[-1], length]), gt25: (map(select(.F >= 25)) | {n: length, exp_wins_ask: (map(.A)|add*1000|round/1000), wins: (map(select(.won))|length)}), lt25: (map(select(.F < 25)) | {n: length, exp_wins_ask: (map(.A)|add*1000|round/1000), wins: (map(select(.won))|length)}), rungs: [[100,250,500,1000][] as $M | (map(select(.post >= 0.8*$M and .post <= 1.25*$M))) as $s | {M:$M, n: ($s|length), dates: ($s|map(.date)|unique|length), q25_F: ($s|map(.F)|sort|if length>0 then .[length/4|floor]|round else null end), med_F: ($s|map(.F)|sort|if length>0 then .[length/2|floor]|round else null end), q75_F: ($s|map(.F)|sort|if length>0 then .[(3*length/4)|floor]|round else null end)}], fit: (map(select(.F >= 25)) | (length) as $n | (map(.lf)|add/$n) as $mx | (map(.lp)|add/$n) as $my | ((map((.lf-$mx)*(.lp-$my))|add)/(map((.lf-$mx)*(.lf-$mx))|add)) as $b | ($my - $b*$mx) as $c | {n:$n, slope:($b*1000|round/1000), icpt:($c*1000|round/1000), resid_sd: ((map((.lp - $c - $b*.lf)*(.lp - $c - $b*.lf))|add/($n-2))|sqrt*1000|round/1000), F_needed: [[100,250,500,1000][] as $M | {M:$M, F: (((($M|log) - $c)/$b)|exp|round)}]}), by_prot: (map(select(.F >= 25)) | group_by(.prot > 0) | map({prot: (.[0].prot > 0), n: length, med_post_over_fair: (map(.post/.F)|sort|.[length/2|floor]*100|round/100)}))}' research/claude_architect/reports/CLA-181_scripts/fills_sp.jsonl
```
The Protected split (Q3b) and the Protected × sports-count × fair-bucket table (Q3c) are the same program grouped by `(.prot > 0)` and by `[(.prot > 0), .nsp, fair bucket]`. Both are reproduced verbatim in the report appendix.

Check: 200 fills at F ≥ 25, exp_wins_ask 1.25, wins 0. Window medians 141 / 349 / 1,067 / 3,682.

## Q4: Builder replay: CLA-369 T3 against kappa order (table 5.1)

Candidate legs are `PROP_CEILING_NO` with a two-sided quote, ask ≤ 0.99 (0.97 for the V400 arm) and a grade. Tiers follow CLA-369 R2: ANCHOR at mid ≥ 0.95 and width ≤ 2c; CORE at mid 0.90–0.95 and width ≤ 5c, or mid 0.85–0.90 and width ≤ 2c. One ticket per slate × sport × rung. Rungs are built independently from the full pool, so the rungs of one slate share legs.

```
jq -s -c 'def build($cands; $target; $pg; $share; $pp): reduce $cands[] as $c ({ch: [], lnF: 0, pg: {}, lad: {}, pl: {}, gl: {}}; if .lnF >= $target then . elif ((.pg[$c.game] // 0) >= $pg) then . elif (.lad[$c.ladder] // false) then . elif ((.pl[$c.unit] // 0) >= $pp) then . elif (((.gl[$c.game] // 0) + $c.la) > ($share * $target)) then . else .ch += [$c] | .lnF += $c.la | .pg[$c.game] = ((.pg[$c.game] // 0) + 1) | .lad[$c.ladder] = true | .pl[$c.unit] = ((.pl[$c.unit] // 0) + 1) | .gl[$c.game] = ((.gl[$c.game] // 0) + $c.la) end); map(select(.cls == "PROP_CEILING_NO" and .a != null and .b != null and .b <= .a and .a <= 0.99 and .y != null and .slate <= "2026-12-26")) | unique_by(.tk) | map(((.a - .b)*100|round) as $w | ((.a + .b)/2) as $m | . + {wc: $w, m: $m, la: (0 - (.a|log)), r: ((($m/.a)|log)/(.a|log)), tier: (if $m >= 0.95 and $w <= 2 then "A" elif $m >= 0.90 and $m < 0.95 and $w <= 5 then "C" elif $m >= 0.85 and $m < 0.90 and $w <= 2 then "C" else "X" end)}) | map(select(.tier != "X")) | group_by([.sport, .slate]) | map(. as $S | {sp: .[0].sport, slate: .[0].slate, npool: length, games: (map(.game)|unique|length)} as $h | [ {v: "a_V369", c: ($S | sort_by([(if .tier == "A" then 0 else 1 end), .r, (0 - .m), .tk])), pg: 6, pp: 2}, {v: "b_kappa_369caps", c: ($S | sort_by([.r, (0 - .m), .tk])), pg: 6, pp: 2}, {v: "c_kappa_cap97_369caps", c: ($S | map(select(.a <= 0.97)) | sort_by([.r, (0 - .m), .tk])), pg: 6, pp: 2}, {v: "d_V400", c: ($S | map(select(.a <= 0.97)) | sort_by([.r, (0 - .m), .tk])), pg: 3, pp: 1}, {v: "e_kappa_cap97_4pg_1pp", c: ($S | map(select(.a <= 0.97)) | sort_by([.r, (0 - .m), .tk])), pg: 4, pp: 1} ][] as $V | [[100,140],[250,400]][] as $R | build($V.c; ($R[1]|log); $V.pg; 0.35; $V.pp) as $T | $h + {v: $V.v, rung: $R[0], built: ($T.lnF >= ($R[1]|log)), n: ($T.ch|length), mu: ($T.ch|map(1 - .m)|add // 0), miss: ($T.ch|map(1 - .y)|add // 0), lpmid: ($T.ch|map(.m|log)|add // 0)}) | flatten | group_by([.sp,.v,.rung]) | map((map(select(.built))) as $B | {sp:.[0].sp, v:.[0].v, rung:.[0].rung, slates: length, built: ($B|length), pool_med: (map(.npool)|sort|.[length/2|floor]), games_med: (map(.games)|sort|.[length/2|floor])} + (if ($B|length) == 0 then {} else {legs:($B|map(.n)|add/length*10|round/10), mu:($B|map(.mu)|add/length*100|round/100), miss:($B|map(.miss)|add/length*100|round/100), pwin_pct_mean:($B|map(.lpmid|exp)|add/length*100000|round/1000), wins:($B|map(select(.miss == 0))|length)} end)) | .[]' research/claude_architect/reports/CLA-268_scripts/stage1_legs_panel.jsonl
```
Check: nba/a_V369/100 built 2 of 18, 73.5 legs, P(win) 0.376%. nba/b_kappa_369caps/100 built 8 of 18, 34.5 legs, 0.562%.

The first, windowed version of this program (report table 5.2, which adds the `n98` and `rbar` columns) uses the same `build` with the four rungs `[[100,140],[250,400],[500,1000],[1000,3000]]` and only arms a and d.

## Q5: Same-player cross-stat NO pairs (table 6.1)

```
jq -s -c 'map(select((.cls == "PROP_CEILING_NO") and .a != null and .b != null and .b <= .a and .a <= 0.99 and .y != null and .slate <= "2026-12-26")) | unique_by(.tk) | map(. + {m: ((.a + .b)/2), wc: ((.a - .b)*100|round)}) | map(select(.m >= 0.85 and .wc <= 5)) | [group_by([.sport,.unit])[] | select(length >= 2) | (group_by(.stat) | map(max_by(.m))) as $u | select(($u|length) >= 2) | [range(0; $u|length) as $i | range($i+1; $u|length) as $j | {sp: $u[0].sport, g: $u[0].game, e: ((1 - $u[$i].m)*(1 - $u[$j].m)), o: ((1 - $u[$i].y)*(1 - $u[$j].y)), e1: ((1 - $u[$i].m) + (1 - $u[$j].m)), o1: ((1 - $u[$i].y) + (1 - $u[$j].y))}][]] | group_by(.sp) | map((length) as $n | (map(.o)|add) as $O | (map(.e)|add) as $E | (group_by(.g) | map((map(.o)|add) - (map(.e)|add))) as $res | {sp: .[0].sp, pairs: $n, games: (map(.g)|unique|length), joint_miss_obs: $O, joint_miss_exp: ($E*100|round/100), ratio: (($O/$E)*100|round/100), se_ratio: ((($res|map(.*.)|add)|sqrt)/$E*100|round/100), single_miss_obs: (map(.o1)|add), single_miss_exp: (map(.e1)|add*10|round/10)}) | .[]' research/claude_architect/reports/CLA-268_scripts/stage1_legs_panel.jsonl
```
Check: NBA 4,840 pairs, joint misses 69 against 35.26, ratio 1.96 (SE 0.27). Single misses 796 against 823.3.

## Q6: Same-game, different-player pairs, by same team (table 6.1)

```
jq -s -c 'map(select((.cls == "PROP_CEILING_NO") and .a != null and .b != null and .b <= .a and .a <= 0.99 and .y != null and .slate <= "2026-12-26")) | unique_by(.tk) | map(. + {m: ((.a + .b)/2), wc: ((.a - .b)*100|round), team: (.unit|split("|")[1][0:3])}) | map(select(.m >= 0.85 and .wc <= 5)) | group_by([.sport,.unit]) | map(max_by(.m)) | [group_by([.sport,.game])[] | . as $u | [range(0; $u|length) as $i | range($i+1; $u|length) as $j | {sp: $u[0].sport, g: $u[0].game, same: ($u[$i].team == $u[$j].team), e: ((1 - $u[$i].m)*(1 - $u[$j].m)), o: ((1 - $u[$i].y)*(1 - $u[$j].y))}][]] | group_by([.sp,.same]) | map((map(.o)|add) as $O | (map(.e)|add) as $E | (group_by(.g) | map((map(.o)|add) - (map(.e)|add))) as $res | {sp: .[0].sp, same_team: .[0].same, pairs: length, joint_obs: $O, joint_exp: ($E*10|round/10), ratio: (($O/$E)*100|round/100), se_ratio: ((($res|map(.*.)|add)|sqrt)/$E*100|round/100)}) | .[]' research/claude_architect/reports/CLA-268_scripts/stage1_legs_panel.jsonl
```
The team is the first three characters of the player code in `unit`. That is a heuristic: it matches the Kalshi ticker convention (`PORJHOLIDAY5`, `WSHTWILSON43`).

## Q7: Final CLA-400 builder replay by window (table 5.2)

```
jq -s -c 'def W: if .slate <= "2026-12-16" then "1train" elif .slate <= "2026-12-25" then "2test" else "3hold" end; def build($cands; $target; $pg; $pp): reduce $cands[] as $c ({ch: [], lnF: 0, pg: {}, lad: {}, pl: {}}; if .lnF >= $target then . elif ((.pg[$c.game] // 0) >= $pg) then . elif (.lad[$c.ladder] // false) then . elif ((.pl[$c.unit] // 0) >= $pp) then . else .ch += [$c] | .lnF += $c.la | .pg[$c.game] = ((.pg[$c.game] // 0) + 1) | .lad[$c.ladder] = true | .pl[$c.unit] = ((.pl[$c.unit] // 0) + 1) end); map(select(.cls == "PROP_CEILING_NO" and .a != null and .b != null and .b <= .a and .a <= 0.97 and .y != null and .slate <= "2026-12-26")) | unique_by(.tk) | map(((.a - .b)*100|round) as $w | ((.a + .b)/2) as $m | . + {m: $m, la: (0 - (.a|log)), r: ((($m/.a)|log)/(.a|log)), ok: (($m >= 0.90 and $w <= 5) or ($m >= 0.85 and $w <= 2))}) | map(select(.ok)) | group_by([.sport, .slate]) | map(. as $S | {sp: .[0].sport, slate: .[0].slate, win: (.[0]|W)} as $h | ($S | sort_by([.r, (0 - .m), .tk])) as $C | [[100,140],[250,400],[500,1000],[1000,3000]][] as $R | build($C; ($R[1]|log); 6; 2) as $T | $h + {rung: $R[0], built: ($T.lnF >= ($R[1]|log)), n: ($T.ch|length), ask: ($T.ch|map(.a)|add/(length|if . == 0 then 1 else . end)), mu: ($T.ch|map(1 - .m)|add // 0), miss: ($T.ch|map(1 - .y)|add // 0), pw: ($T.ch|map(.m|log)|add // 0|exp), maxg: ($T.ch|group_by(.game)|map(length)|max), p2: ($T.ch|group_by(.unit)|map(select(length > 1))|length)}) | flatten | group_by([.sp,.rung,.win]) | map((map(select(.built))) as $B | {sp:.[0].sp, rung:.[0].rung, win:.[0].win, slates: length, built: ($B|length)} + (if ($B|length) == 0 then {} else {legs:($B|map(.n)|add/length*10|round/10), ask:($B|map(.ask)|add/length*1000|round/1000), mu:($B|map(.mu)|add/length*100|round/100), miss:($B|map(.miss)|add/length*100|round/100), sum_d:($B|map(.miss - .mu)|add*100|round/100), pwin_pct:($B|map(.pw)|add/length*100000|round/1000), wins:($B|map(select(.miss == 0))|length), pairs_same_player:($B|map(.p2)|add/length*10|round/10)} end)) | .[]' research/claude_architect/reports/CLA-268_scripts/stage1_legs_panel.jsonl
```
A variant with a one-per-team cap for NHL (`pt`) and one leg per player built no NHL ticket at any rung. The NBA numbers for that variant are in report table 5.3.

## Q8: Dabble top-16 against no-vig and capped credit (section 8)

```
jq -s -c 'map(select(.p_anchor != null and .y != null)) | group_by(.slate) | map(select(length >= 16)) | map(sort_by([(0 - .p_anchor), .leg]) | .[0:16] | {slate: .[0].slate, hits: (map(.y)|add), e_nv: (map(.p_anchor)|add), e_cap: (map([.p_anchor, 0.955]|min)|add), top: (map(select(.p_anchor >= 0.955))|length)}) | {slips: length, hits: (map(.hits)|add), e_nv: (map(.e_nv)|add*100|round/100), e_cap: (map(.e_cap)|add*100|round/100), slips_with_top: (map(select(.top > 0))|length), legs_top: (map(.top)|add), early: (map(select(.slate <= "2026-12-05"))|{n: length, hits: (map(.hits)|add), e_nv: (map(.e_nv)|add*100|round/100)}), late: (map(select(.slate > "2026-12-05"))|{n: length, hits: (map(.hits)|add), e_nv: (map(.e_nv)|add*100|round/100)}), hit_dist: (group_by(.hits)|map({h: .[0].hits, n: length}))}' research/claude_architect/reports/CLA-274_scripts/dabble_gap_legs_graded.jsonl
```

## Q9: Calculator (rung table 4.2, binomial and Poisson checks)

```
jq -c '{lb92: (pow(0.05; (1/92))*10000|round/10000), p92_at_ask: (pow(0.975; 92)*1000|round/1000), pois0_125: ((0 - 1.25)|exp*1000|round/1000), pois_le2_4965: (((0 - 4.965)|exp) * (1 + 4.965 + 4.965*4.965/2)*1000|round/1000), pois0_534: ((0 - 5.34)|exp*10000|round/10000), rungs: [[[100,140],[250,400],[500,1000],[1000,3000]][] as $R | ($R[1]|log) as $L | {M: $R[0], F: $R[1], lnF: ($L*100|round/100), r: [[0, 0.04, 0.12, 1.0][] as $r | {r: $r, pwin_pct: ((0 - (1 + $r)*$L)|exp*1000000|round/10000), usd_per_usd: (($R[0] * ((0 - (1 + $r)*$L)|exp))*1000|round/1000), usd_per_250: (($R[0] * 2.5 * ((0 - (1 + $r)*$L)|exp))*100|round/100)}]}]}' <<< '{}'
```
`pwin_pct` prints the percentage rounded to four decimals.

## Traps found while doing this

- CLA-369's "test" window in P1/P2 includes Dec 26, the date it calls the holdout. Q1 separates them.
- With p_leg = mid, CLA-369's drag ratio r is the half-spread alone: r = ln(1 − w/2a)/ln a > 0 for every quoted leg. The class r values in its table 4.2 (≤ 0 for NO props) never reach the port.
- In CLA-369's port, `w = round(((a or 0) - (b or 0)) * 100)`. A leg with an ask but no bid therefore gets w = ask in cents (≥ 85), and V2 vetoes it. So the `ncaab_fallback` path can never admit a leg.
- In the port, a TAIL_NO leg at mid ≥ 0.95 with width ≤ 2c is tiered ANCHOR before the BOOSTER branch runs, so the booster count cap B1 is skipped for it.
