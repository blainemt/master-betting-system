# CLA-631 scripts: MLB-03 live and sharp-market integration

Report: `../cla-631_live_and_sharp_market_integration_barrel_and_pull_air_ball_v.md`.

Run on 2026-12-28 from 5:47 AM PT, from the repo root, with inline single-quoted `jq`. `python3 -c` needed approval and was not used. No SQLite database was opened. No game from 2026-12-27 onward was read; the newest game in any file used here is 2025-08-16.

Path aliases used below:

- `S046` = `research/claude_architect/reports/CLA-046_scripts`
- `S121` = `research/claude_architect/reports/CLA-121_scripts`
- `S257` = `research/claude_architect/reports/CLA-257_scripts`
- `S352` = `research/claude_architect/reports/CLA-352_scripts`
- `S497` = `research/claude_architect/reports/CLA-497_scripts`
- `RAW` = `research/freebuff_runs/fbq530_work/raw`
- `J` = `research/claude_architect/reports/CLA-631_scripts/j631.jsonl`

## Files

| File | Rows | What |
|---|---:|---|
| `j631.jsonl` | 6,476 | MLB games 2023-03-30 to 2025-08-16 (g352 plus the CLA-497 Athletics rescue). Each row has the first-pitch wind class and projections, temperature, roof, SBR open total `tol` and over price `top`, close `tl` and `tp`, open-to-close move `mv = tl − tol`, book spread of totals `tbw`, final total `tot`, runs through five innings `r5` (both teams), innings played `inn`, and the CLA-121 market-only tail probabilities `pc` (NO Over rungs close+6..+9) and `pf` (YES Over rungs close−5..−7) for 2024–2025. Two rows have no line score (`r5` null). |
| `p3_steam_wind.json` | 1 | Pass 3 output: wind slope by move direction, tail-leg cells by steam bucket and by wind × steam. |
| `p6_live5.json` | 1 | Pass 6 output: live end-of-5 re-price calibration overall, by season, wind class, early-run band, steam bucket. |

## Pass 1: join (6,476 of 6,476 g352 + rescue rows joined)

Key = date | home code (from `RAW/teams.json` via the line-score `hid`) | home runs | away runs. SBR codes mapped CHW→CWS, WAS→WSH, ARI→AZ, OAK→ATH. SBR rows are taken from `sbr_games.jsonl` without the `gt` filter (see CLA-497), requiring non-null open and close totals and prices.

```
cat RAW/teams.json S121/ls.jsonl S352/g352.jsonl S497/g497_rescued_ath.jsonl S257/gw.jsonl S046/sbr_games.jsonl | jq -c -n '{"CHW":"CWS","WAS":"WSH","ARI":"AZ","OAK":"ATH"} as $M | (reduce inputs as $r ({T:{}, L:{}, G:{}, W:{}, O:{}}; if ($r|has("teams")) then .T = ($r.teams | map({key:(.id|tostring), value:.abbreviation}) | from_entries) elif ($r|has("h5")) then .L[$r.pk|tostring] = $r elif ($r|has("wc")) then .G[$r.pk|tostring] = $r elif ($r|has("w_cf")) then .W[$r.pk|tostring] = $r elif ($r|has("tb")) then (if ($r.d >= "2023-01-01" and $r.tl != null and $r.tol != null and $r.tp != null and $r.top != null) then .O["\($r.d)|\($M[$r.h] // $r.h)|\($r.hs)|\($r.as)"] = $r else . end) else . end)) as $Z | $Z.G | to_entries[] | .value as $g | $Z.L[.key] as $l | select($l != null) | ($Z.T[$l.hid|tostring]) as $h | $Z.O["\($g.d)|\($h)|\($g.rh)|\($g.ra)"] as $s | select($s != null) | ($Z.W[.key]) as $w | {pk:$g.pk, y:$g.y, d:$g.d, t:$l.t, vn:$g.vn, home:$h, roof:$g.roof, T:$g.T, ws:$g.ws, wo:$g.wo, wc:$g.wc, w_cf:($w.w_cf // null), w_lat:($w.w_lat // null), tl:$g.tl, tp:$g.tp, tol:$s.tol, top:$s.top, mv:($g.tl - $s.tol), tbw:(($s.tb // {}) | [.[] | .[0]] | if length > 1 then (max - min) else null end), tot:$g.tot, r5:($l.h5 + $l.a5), inn:$l.inn, pc:$g.pc, pf:$g.pf, src:($g.src // "g352")}' > J
```

## Pass 2: weather absorption slopes (report §3.1)

One-regressor OLS with date-clustered sandwich SE on open-air games, for `mv`, `ro = tot − tol` and `rc = tot − tl` on `wo` (signed wind out, mph), `w_cf` (projected centre-field wind) and `Tn = T // 70` (°F), pooled and by season.

```
jq -c -s 'def r4: (. * 10000 | round / 10000); def ols($yf; $xf): (map(.[$xf])|add/length) as $mx | (map(.[$yf])|add/length) as $my | (map((.[$xf]-$mx)*(.[$xf]-$mx))|add) as $sxx | (map((.[$xf]-$mx)*(.[$yf]-$my))|add/$sxx) as $b | ($my - $b*$mx) as $a | (group_by(.d) | map((map((.[$xf]-$mx)*(.[$yf] - $a - $b*.[$xf]))|add) as $s | $s*$s) | add | sqrt / $sxx) as $se | {n:length, b:($b|r4), se:($se|r4), t:(($b/$se)*100|round/100)}; map(select(.r5 != null and (.roof|not) and .w_cf != null) | . + {ro:(.tot - .tol), rc:(.tot - .tl), Tn:(.T // 70)}) as $A | [ ["mv","wo"],["ro","wo"],["rc","wo"],["mv","w_cf"],["ro","w_cf"],["rc","w_cf"],["mv","Tn"],["ro","Tn"],["rc","Tn"] ] | map(. as $p | {y:$p[0], x:$p[1], all:($A|ols($p[0];$p[1])), by:([2023,2024,2025] | map(. as $yy | ($A|map(select(.y==$yy))|ols($p[0];$p[1])) + {yr:$yy}))}) | .[]' J
```

## Pass 3: stale-close test and tail cells (report §3.2–3.3)

Writes `p3_steam_wind.json`. Move groups: `flat` (mv = 0, plus wind-zero games), `with` (mv and wo same sign), `against`. Steam buckets: `up1` (mv ≥ 1), `up05`, `flat`, `dn05`, `dn1`. Tail legs as in CLA-352: C k = NO Over at floor(close + k) + 0.5 with q = 1 − pc[k−6]; F k = YES Over at floor(close − k) + 0.5 with q = 1 − pf[k−5]. z is date-clustered in this file; the report quotes the independent-null z for small cells (all-hit cells make the clustered z degenerate, CLA-446 trap).

The program is the one in the session log; it is the Pass 4 program below with `ols("rc";"wo")` by move group added.

## Pass 4: steam bucket residuals and up1 legs by season (report §3.4)

```
jq -c -s 'def r2: (. * 100 | round / 100); def r3: (. * 1000 | round / 1000); def legs: . as $g | [ (7,8,9) as $k | {c:"C\($k)", h:(if $g.tot <= (($g.tl + $k)|floor) then 1 else 0 end), q:(1 - $g.pc[$k-6])} ] + [ (5,6) as $k | {c:"F\($k)", h:(if $g.tot > (($g.tl - $k)|floor) then 1 else 0 end), q:(1 - $g.pf[$k-5])} ]; def zi: if length == 0 then null else ((map(.h - .q)|add) / ((map(.q*(1-.q))|add)|sqrt)) end; def summ: if length == 0 then null else {n:length, hit:(map(.h)|add/length*100|r2), q:(map(.q)|add/length*100|r2), miss:(map(1-.h)|add), emiss:(map(1-.q)|add|r2), z:(zi|r2)} end; def se: (length) as $n | (add/$n) as $m | ((map((. - $m)*(. - $m))|add)/($n-1)/$n|sqrt); def st: if .mv >= 1 then "up1" elif .mv >= 0.5 then "up05" elif .mv <= -1 then "dn1" elif .mv <= -0.5 then "dn05" else "flat" end; map(select(.r5 != null) | . + {s:st}) as $A | {resid:([$A[] | {y, s, rc:(.tot - .tl), ro:(.tot - .tol)}] | group_by(.s) | map({s:.[0].s, n:length, rc:(map(.rc)|add/length|r3), rc_se:(map(.rc)|se|r3), ro:(map(.ro)|add/length|r3), by:(group_by(.y)|map([.[0].y, length, (map(.rc)|add/length|r3)]))})), up1_legs:([$A[] | select(.y >= 2024 and .pc != null and .s == "up1") | . as $g | legs[] | . + {y:$g.y}] | group_by(.c) | map({c:.[0].c, all:summ, by:(group_by(.y)|map({y:.[0].y} + summ))}))}' J
```

## Pass 5: close-band-matched control and weather share of up1 games (report §3.4)

Bands: a ≤ 7.5, b 8–8.5, c 9–9.5, d ≥ 10. `wx` = open air and (wind out ≥ 10 mph or T ≥ 85 °F). The control hit rate weights non-up1 legs in each band by the up1 band counts. Program in the session log; structure as Pass 4 with `group_by(.b)` weighting.

## Pass 6: live end-of-5 re-price (report §3.5)

For test season Y in {2024, 2025}, the late-run distribution L = tot − r5 is taken from all games with y < Y in the same close band (empirical CDF, no smoothing). For each test game and each half-run rung R = floor(close) + j + 0.5, j = −6..11: live NO Over p = P(L ≤ floor(R − r5)), live YES Over p = 1 − that. Legs with 0.85 ≤ p ≤ 0.99 are scored. Games that ended before nine innings are dropped. Writes `p6_live5.json`. This pass took about 3 minutes (a table-based CDF would be faster).

```
jq -c -s 'def r2: (. * 100 | round / 100); def band: if .tl <= 7.5 then 0 elif .tl <= 8.5 then 1 elif .tl <= 9.5 then 2 else 3 end; def zi: if length == 0 then null else ((map(.h - .p)|add) / ((map(.p*(1-.p))|add)|sqrt)) end; def zg: if length == 0 then null else ((map(.h - .p)|add) / ((group_by(.pk)|map((map(.h - .p)|add) as $s | $s*$s)|add)|sqrt + 0.000001)) end; def summ: if length == 0 then null else {n:length, g:(map(.pk)|unique|length), hit:(map(.h)|add/length*100|r2), p:(map(.p)|add/length*100|r2), ex:((map(.h - .p)|add/length)*100|r2), zi:(zi|r2), zg:(zg|r2), brier:((map((.h - .p)*(.h - .p))|add/length)*10000|round/10000)} end; map(select(.r5 != null and .inn >= 9) | . + {b:band, L:(.tot - .r5)}) as $A | [2024, 2025] | map(. as $Y | ($A | map(select(.y < $Y))) as $TR | ([range(0;4)] | map(. as $bb | ($TR | map(select(.b == $bb)) | map(.L))) ) as $H | $A[] | select(.y == $Y) | . as $g | ($H[$g.b]) as $hist | ($hist|length) as $nh | [range(-6;12) | . as $j | ((($g.tl|floor) + $j) + 0.5) as $R | (($R - $g.r5)|floor) as $cap | (if $cap < 0 then 0 else ([$hist[] | select(. <= $cap)]|length) / $nh end) as $pno | {pk:$g.pk, d:$g.d, y:$Y, wc:$g.wc, mv:$g.mv, r5:$g.r5, e5:($g.r5 - $g.tl*5/9), R:$R, side:"NO", p:$pno, h:(if $g.tot < $R then 1 else 0 end)}, {pk:$g.pk, d:$g.d, y:$Y, wc:$g.wc, mv:$g.mv, r5:$g.r5, e5:($g.r5 - $g.tl*5/9), R:$R, side:"YES", p:(1 - $pno), h:(if $g.tot > $R then 1 else 0 end)}] | .[] | select(.p >= 0.85 and .p <= 0.99)) | . as $L | {all:(group_by(.side)|map({side:.[0].side} + summ)), by_y:(group_by([.side,.y])|map({side:.[0].side, y:.[0].y} + summ)), by_wc:(group_by([.side,.wc])|map({side:.[0].side, wc:.[0].wc} + summ)), by_e5:(map(. + {eb:(if .e5 <= -1.5 then "lo" elif .e5 >= 1.5 then "hi" else "mid" end)}) | group_by([.side,.eb])|map({side:.[0].side, eb:.[0].eb} + summ)), by_steam:(map(. + {sb:(if .mv >= 1 then "up1" elif .mv <= -1 then "dn1" else "lt1" end)}) | group_by([.side,.sb])|map({side:.[0].side, sb:.[0].sb} + summ)), out10_hi:(map(select(.wc == "out10" and .e5 >= 1.5)) | group_by(.side) | map({side:.[0].side} + summ))}' J > p6_live5.json
```

## Pass 7: one-parameter walk-forward tilt (report §3.4)

For each cell, an offset δ on logit(q) is fitted by bisection on one season so the mean tilted probability equals the training hit rate (capped at 0.995), then applied to the other season. Brier is reported with and without δ.

```
jq -c -s 'def r2: (. * 100 | round / 100); def lg: (. / (1 - .)) | log; def sg: 1 / (1 + ((0 - .)|exp)); def legs: . as $g | [ (5,6) as $k | {c:"F\($k)", h:(if $g.tot > (($g.tl - $k)|floor) then 1 else 0 end), q:(1 - $g.pf[$k-5])} ] + [ (8,9) as $k | {c:"C\($k)", h:(if $g.tot <= (($g.tl + $k)|floor) then 1 else 0 end), q:(1 - $g.pc[$k-6])} ]; def fit: . as $R | (map(.h)|add/length) as $t | (if $t >= 0.995 then 0.995 else $t end) as $tt | (reduce range(0;60) as $i ([-4, 4]; ((.[0] + .[1]) / 2) as $m | if (($R | map(((.q|lg) + $m)|sg) | add/length) < $tt) then [$m, .[1]] else [.[0], $m] end)) | (.[0] + .[1]) / 2; def brier($d): map((((.q|lg) + $d)|sg) as $p | (.h - $p)*(.h - $p)) | add/length; [.[] | select(.r5 != null and .y >= 2024 and .pc != null) | . as $g | legs[] | . + {y:$g.y, up1:($g.mv >= 1), wx:(($g.roof|not) and ($g.wo >= 10 or ($g.T // 70) >= 85))}] as $L | [ {cell:"F6 up1", f:"up1", c:"F6"}, {cell:"F5 up1", f:"up1", c:"F5"}, {cell:"C9 up1wx", f:"up1wx", c:"C9"}, {cell:"C8 up1wx", f:"up1wx", c:"C8"} ] | map(. as $K | ($L | map(select(.c == $K.c and .up1 and ($K.f == "up1" or .wx)))) as $S | [[2024,2025],[2025,2024]] | map(. as $f | ($S | map(select(.y == $f[0]))) as $R | ($S | map(select(.y == $f[1]))) as $T | ($R | fit) as $d | {cell:$K.cell, train:$f[0], test:$f[1], ntr:($R|length), nte:($T|length), delta:($d*100|round/100), hit_te:($T|map(.h)|add/length*100|r2), q_te:($T|map(.q)|add/length*100|r2), p_te:($T|map(((.q|lg) + $d)|sg)|add/length*100|r2), brier_base:(($T|brier(0))*10000|round/10000), brier_tilt:(($T|brier($d))*10000|round/10000)})) | .[] | .[]' J
```
