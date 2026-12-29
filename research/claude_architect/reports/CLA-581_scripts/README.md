# CLA-581 scripts: follow-through on CLA-547 (marginal effect of adding one leg, cross-sport)

Run 2026-12-28 PT, Claude Architect worker 2. Python needs approval in this runner, so every number in the report
comes from single-line jq programs run from `research/claude_architect/reports/`. No database was opened, no network
call was made, and no outcome dated Dec 27, 2026 or later was read (inputs end Dec 26; the tracker panel ends Dec 25).

## Inputs (existing sibling extracts, read-only)

| File | Rows | Use |
|---|---|---|
| `CLA-455_scripts/loo_legs.jsonl` | 13,076 | leave-one-out ticket-legs with `credit` = A/(A+f), ask `a`, outcome `y`, sport `sp` |
| `CLA-079_scripts/obs.jsonl` | 672 (409 all-core with A, P, day) | fills: ask product `A`, paid price `P`, `sport_ln` |
| `CLA-182_scripts/panel.jsonl` | 31,103 (21,730 at 80–99.5c with mid) | tracker universe Dec 3–25: ask `a`, bid `b`, `mid`, width `w`, outcome `y`, game `g`, sport `s` (NBA, NCAAB, NHL only) |
| `CLA-547_scripts/ul.jsonl` | 8,014 | unique placed legs with `kgmax` (solo = 1) |

## Programs

Q1. Decompose the CLA-547 P5 gap into calibration and arithmetic terms (`hit − need = (hit − a) − (1 − c)(1 − a)`):
```
jq -s -c 'map(select(.a >= 0.80 and .a < 0.995 and .credit != null)) | map(. + {need:(.credit * .a + 1 - .credit), mech:((1 - .credit) * (1 - .a)), band:(if .credit >= 0.9 then "c90" elif .credit >= 0.6 then "c60" else "clo" end)}) | def zz(f): (group_by(.d) | map(map(f)|add)) as $q | ($q|add) / ((($q|map(. * .))|add)|sqrt + 1e-12); def cell: {n:length, days:(map(.d)|unique|length), c:((map(.credit)|add/length)*1000|round/1000), gap:(((map(.y - .need)|add)/length)*1000|round/10), cal:(((map(.y - .a)|add)/length)*1000|round/10), z_cal:(zz(.y - .a)*100|round/100), mech:(((map(.mech)|add)/length)*1000|round/10), add_ok:(map(select(.a >= .need + 0.005))|length)}; ([group_by([.band, .sp])[] | {band:.[0].band, sp:.[0].sp} + cell] + [group_by(.band)[] | {band:.[0].band, sp:"all"} + cell] + [{band:"all", sp:"all"} + cell, {maxcredit:(map(.credit)|max), mincredit:(map(.credit)|min)}]) | .[]' CLA-455_scripts/loo_legs.jsonl
```

Q2. Weekly dollar floor and posted-vs-paid by posted region (fills, all-core):
```
jq -s -c 'def med: sort | if length == 0 then null else .[(length/2|floor)] end; map(select(.A != null and .P != null and .day != null and .A > 0 and .P > 0 and .all_core == true)) | map(. + {wk:(.day[0:8] + (if (.day[8:10]|tonumber) <= 7 then "a" elif (.day[8:10]|tonumber) <= 14 then "b" elif (.day[8:10]|tonumber) <= 21 then "c" else "d" end)), post:(1/.A), paid:(1/.P)}) | [group_by(.wk)[] | {wk:.[0].wk, n:length, n20:(map(select(.post >= 20))|length), f_med:((map(select(.post >= 20) | .P - .A)|med) // null | if . == null then null else (.*100000|round/100000) end), paid_max:(map(.paid)|max|round), post_med:(map(.post)|med|round), paid_med:(map(.paid)|med|round), p_lt_a:(map(select(.P < .A))|length)}], [group_by(if .post < 20 then "a<20" elif .post < 100 then "b20-100" elif .post < 300 then "c100-300" elif .post < 1000 then "d300-1000" else "e1000+" end)[] | {reg:(.[0].post | if . < 20 then "a<20" elif . < 100 then "b20-100" elif . < 300 then "c100-300" elif . < 1000 then "d300-1000" else "e1000+" end), n:length, post_med:(map(.post)|med|round), paid_med:(map(.paid)|med|round), ratio_med:(map(.paid/.post)|med*1000|round/1000), f_med:((map(.P - .A)|med)*100000|round/100000)}]' CLA-079_scripts/obs.jsonl
```

Q3. Log-log elasticity `d ln(paid) / d ln(posted)` by posted region and by dominant sport (OLS, with SE):
```
jq -s -c 'map(select(.A != null and .P != null and .day != null and .A > 0 and .P > 0 and .all_core == true)) | map(. + {x:(-(.A|log)), yv:(-(.P|log)), dom:((.sport_ln // {}) | to_entries | if length == 0 then "na" else (max_by(.value) | .key) end)}) | def ols: (length) as $n | (map(.x)|add/$n) as $mx | (map(.yv)|add/$n) as $my | (map((.x-$mx)*(.x-$mx))|add) as $sxx | (map((.x-$mx)*(.yv-$my))|add) as $sxy | ($sxy/$sxx) as $b | (map((.yv - $my - $b*(.x-$mx)) | . * .)|add/($n-2)) as $s2 | {n:$n, slope:($b*1000|round/1000), se:((($s2/$sxx)|sqrt)*1000|round/1000), mx:($mx*100|round/100)}; [{reg:"all"} + ols], [group_by(if .x < (20|log) then "a<20" elif .x < (100|log) then "b20-100" elif .x < (300|log) then "c100-300" elif .x < (1000|log) then "d300-1000" else "e1000+" end)[] | select(length > 10) | {reg:(.[0].x | if . < (20|log) then "a<20" elif . < (100|log) then "b20-100" elif . < (300|log) then "c100-300" elif . < (1000|log) then "d300-1000" else "e1000+" end)} + ols], [map(select(.x >= (20|log))) | group_by(.dom)[] | select(length > 10) | {dom:.[0].dom} + ols]' CLA-079_scripts/obs.jsonl
```

Q4. Tracker calibration by sport × class × ask band, and by spread-to-miss ratio `rho = (a − mid)/(1 − a)` (game-clustered z). Same `zz`/`cell` pattern as Q1, grouping by `[.s, .cls, ab]` and by `[.s, rb]` with `rb` cut at 0.10 / 0.25 / 0.60.

Q5. Walk-forward Brier (date-blocked, shrink k = 200, test Dec 15–25): arms ask, mid, mid + rho-bin offset, mid + sport × rho-bin, mid + sport × class × rho-bin. Same reduce pattern as CLA-547 P2 with `.mid` as the base and offsets learned on `y − mid` from earlier dates only.

Q6. Paired block-build replay under live vetoes (ask < 0.98, width ≤ 0.05, ≤ 3 legs per game, one leg per player/line family, ≤ 26 legs), floors mid ≥ 0.85 / 0.90, log-posted budgets T = 0.25 / 0.35 / 0.50; arm A = ask descending (current placer "safest first"), arm C = efficiency `e = ln a / ln mid` descending; only day × sport groups where both arms reach T:
```
jq -s -c 'map(select(.a >= 0.80 and .a < 0.98 and .w <= 0.05 and .y != null and .mid != null and .mid > 0.5)) | map(. + {e:((.a|log)/(.mid|log)), pk:(.l | sub("-[0-9.]+:(yes|no)$"; ""))}) | def build(k; T): sort_by(k) | reduce .[] as $l ({legs:[], G:0, gc:{}, pc:{}}; if .G >= T or (.legs|length) >= 26 then . elif (.gc[$l.g] // 0) >= 3 then . elif .pc[$l.pk] then . else .legs += [$l] | .G += (-($l.a|log)) | .gc[$l.g] = ((.gc[$l.g] // 0) + 1) | .pc[$l.pk] = true end); def tk(T): if .G >= T then {ok:1, nl:(.legs|length), miss:(.legs|map(1 - .y)|add), xa:(.legs|map(1 - .a)|add), xm:(.legs|map(1 - .mid)|add), win:(if (.legs|map(.y)|min) == 1 then 1 else 0 end), pw:(.legs|map(.mid|log)|add|exp), ask:(.legs|map(.a)|add/length), rho:(.legs|map((.a - .mid)/(1 - .a))|add/length)} else {ok:0} end; def sm(f): {lp:((map(f.nl)|add/length)*10|round/10), ask:((map(f.ask)|add/length)*1000|round/10), rho:((map(f.rho)|add/length)*1000|round/1000), miss:((map(f.miss)|add/length)*100|round/100), xa:((map(f.xa)|add/length)*100|round/100), xm:((map(f.xm)|add/length)*100|round/100), wins:(map(f.win)|add), pw_mid:((map(f.pw)|add)*10|round/10)}; [0.85, 0.90] as $F | [ $F[] as $f | [0.25, 0.35, 0.50] [] as $T | [group_by([.d, .s])[] | map(select(.mid >= $f)) | {d:.[0].d, s:.[0].s, A:(build(-.a; $T) | tk($T)), C:(build(-.e; $T) | tk($T))} | select(.A.ok == 1 and .C.ok == 1)] | {floor:$f, T:$T, groups:length, sports:(group_by(.s)|map({(.[0].s):length})|add), A:sm(.A), C:sm(.C), dCA_excess_miss_ask:(map((.C.miss - .C.xa) - (.A.miss - .A.xa)) | {m:((add/length)*100|round/100), z:((add/((map(. * .)|add)|sqrt))*100|round/100)}), dCA_miss:(map(.C.miss - .A.miss) | {m:((add/length)*100|round/100), z:((add/((map(. * .)|add)|sqrt))*100|round/100)}), by_s:(group_by(.s)|map({s:.[0].s, n:length, dmiss:((map(.C.miss - .A.miss)|add/length)*100|round/100), A_w:(map(.A.win)|add), C_w:(map(.C.win)|add), A_pw:((map(.A.pw)|add)*10|round/10), C_pw:((map(.C.pw)|add)*10|round/10)}))} ] | .[]' CLA-182_scripts/panel.jsonl
```
(An earlier unvetoed version, with arm B = ask-desc and width ≤ 0.03, was also run and is counted in the ledger.)

Q7. Jackknife of S547-1 (NHL solo player-NO, 80–99.5c) by slate, with slate- and game-clustered z, on `CLA-547_scripts/ul.jsonl`.

Q8. Dabble-style 16-leg pick (NBA + NHL tracker legs, ≤ 3 per game, one per player/line), by ask vs by mid, per day.

## Traps

- `--argjson T 220` and shell `for` loops are refused by the runner; hard-code constants.
- One-leg-per-game blocks cannot reach 220x posted on any day × sport in the tracker panel (the placer doc already notes this). Use log-budget blocks and compare arms only on groups where every arm reaches the budget.
- The tracker panel's NBA/NHL `ceil` rows are player NO ceilings and its NBA `floor` rows are standard (non-`*PROT`) YES: both are ineligible on live Kalshi tickets. The replay tests the spread arithmetic, not live classes.
