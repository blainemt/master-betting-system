# CLA-158 helper files

Every number in the CLA-158 report was computed with inline `jq` (Python and DuckDB were refused in the runner). No SQLite database was opened. `cla158_en_share_shadow.py` is a prototype that has **not been executed**; run `python3 cla158_en_share_shadow.py --selftest` first and expect `PASS`.

Each program below is one line with no apostrophes; paste it between single quotes.

## Files

| File | Rows | Content |
|---|---:|---|
| `en_games.jsonl` | 600 | Per game (2026-09-29 to 2026-12-22): `S` pulled-goalie seconds (`apA` away goalie pulled, all; `hpA` home; `apL` / `hpL` period 3 with the pulled team trailing), `m55` score `[home, away]` at 55:00, `hg` / `ag` final goals without the shootout, `lpt`, and `P` (36 skaters) |
| `box_toi.jsonl` | 21,600 | `[game id, player id, TOI seconds, plus-minus]` |
| `en_feat.jsonl` | 21,600 | Per skater-game: `y` tonight's outcomes, `tg` tonight's team sums, and strictly prior sums `A` (player), `TA` (team), `OA` (opponent), `LG` (league) |
| `en_lab.jsonl` | 12,217 | Eligible rows Nov 1–Dec 22 with derived indices `f`, fold, and tercile labels `t` (0 low, 2 high) from the 14 days before each fold |
| `en_prod.jsonl` | 10,317 | `en_lab` joined to the production v3 pmfs (`sp` SOG, `pp` points) from `CLA-068_scripts/joined.jsonl` |
| `en_legs.jsonl` | 82,536 | One row per player-game, market (`s`, `p`) and rung `k`: `py` production P(stat >= k), `pt` tilted, `pt3` tilted at 3x, `hy` outcome |
| `en_oracle.jsonl` | 82,536 | Same rungs with `po`, the tilt that uses tonight's realised team seconds |
| `kl158.jsonl` | 2,101 | Tracked Kalshi `KXNHLPTS` legs (`CLA-150_scripts/kl150.jsonl`) joined on date + letters-only lowercase name, with indices and pulled-goalie point parts |
| `placed_nhl_rows.jsonl` | 1,829 | NHL rows of `research/loss_autopsy/legs_all.jsonl` |
| `res_T*.json` | | Printed results (report appendix B maps them to sections) |

Per-skater fields in `en_games.jsonl` `P` (absent means 0): `ev` all event involvements; `eo` involvements with the **opposing** goalie pulled (EN-for); `xo` with the player's **own** goalie pulled (six-on-five); `eoL` / `xoL` the same in period 3 while leading / trailing; `g`, `a`, `s` goals, assists, shots on goal; `g_eo`, `a_eo`, `s_eo`, `g_xo`, `a_xo`, `s_xo` the parts in each state.

Index fields in `f`: `evsh`, `toish`, `reo`, `rxo`, `ceo`, `cxo`, `xeo`, `xxo`, `sdif`, `eos`, `xos`, `ents`, `xnts`, `Fp`, `Fs` (definitions in report section 3).

## Conventions

- Date-clustered standard error: with per-date sums `num_d`, `den_d` and `G` dates, `mu = sum(num)/sum(den)`, `se = sqrt(G/(G-1) * sum_d (num_d - mu*den_d)^2) / sum(den)`.
- High-minus-low contrast (`res_T13_*.json`): with bucket means `m_hi`, `m_lo` of `e = hit - claim` and bucket sizes `N_hi`, `N_lo`, per date `u_d = sum_hi(e - m_hi)/N_hi - sum_lo(e - m_lo)/N_lo`; `se = sqrt(G/(G-1) * sum_d u_d^2)`.
- Floor = YES leg with production probability >= 0.90; ceiling = NO leg with production probability >= 0.90 (`py <= 0.1`).
- Flip: `stat >= k and stat - (EN-for part) - (six-on-five part) < k`.
- Tilt of a pmf by a factor F: `p'(x) = p(x) * F^x / Z`.
- Folds `[cut-window start, test start, test end)`: `2026-10-18 / 11-01 / 11-15`, `11-01 / 11-15 / 11-29`, `11-15 / 11-29 / 12-11`, `11-27 / 12-11 / 12-23`.
- Frozen constants: state shares before Nov 1 (points 0.0454 EN-for, 0.0339 six-on-five; SOG 0.0061, 0.0256); prior weights 20 events and 10 team games; oracle league seconds 30.5.

## Program 1: state extraction (`cat <pbp dir>/*.json | jq -c '<program>' > en_games.jsonl`, about 2 minutes)

```
. as $g | $g.homeTeam.id as $hid | (reduce $g.rosterSpots[] as $r ({}; .[($r.playerId | tostring)] = {s: (if $r.teamId == $hid then "h" else "a" end), pos: $r.positionCode})) as $R | [$g.plays[] | select(.periodDescriptor.periodType != "SO") | {pn: .periodDescriptor.number, t: ((.periodDescriptor.number - 1) * 1200 + (.timeInPeriod | split(":") | (.[0] | tonumber) * 60 + (.[1] | tonumber))), sc: (.situationCode // "1551"), ty: .typeDescKey, d: (.details // {})}] as $P | [foreach $P[] as $p ({hsc: 0, asc: 0, out: null}; .out = ($p + {hsc: .hsc, asc: .asc}) | if $p.ty == "goal" then .hsc = ($p.d.homeScore // .hsc) | .asc = ($p.d.awayScore // .asc) else . end; .out)] as $Q | (reduce $Q[] as $q ({}; ($q.sc[0:1] == "0") as $ap | ($q.sc[3:4] == "0") as $hp | ($q.pn == 3) as $p3 | reduce ([$q.d.winningPlayerId, $q.d.losingPlayerId, $q.d.hittingPlayerId, $q.d.hitteePlayerId, $q.d.shootingPlayerId, $q.d.blockingPlayerId, $q.d.playerId, $q.d.scoringPlayerId, $q.d.assist1PlayerId, $q.d.assist2PlayerId, $q.d.committedByPlayerId, $q.d.drawnByPlayerId] | map(select(. != null) | tostring) | .[]) as $id (.; ($R[$id].s // "x") as $s | (($s == "h" and $ap) or ($s == "a" and $hp)) as $eo | (($s == "h" and $hp) or ($s == "a" and $ap)) as $xo | (if $s == "h" then ($q.hsc - $q.asc) else ($q.asc - $q.hsc) end) as $lead | .[$id].ev += 1 | (if $eo then .[$id].eo += 1 else . end) | (if $xo then .[$id].xo += 1 else . end) | (if $eo and $p3 and $lead > 0 then .[$id].eoL += 1 else . end) | (if $xo and $p3 and $lead < 0 then .[$id].xoL += 1 else . end) | (if $q.ty == "goal" and ($q.d.scoringPlayerId | tostring) == $id then .[$id].g += 1 | .[$id].s += 1 | (if $eo then .[$id].g_eo += 1 | .[$id].s_eo += 1 else . end) | (if $xo then .[$id].g_xo += 1 | .[$id].s_xo += 1 else . end) else . end) | (if $q.ty == "goal" and (($q.d.assist1PlayerId | tostring) == $id or ($q.d.assist2PlayerId | tostring) == $id) then .[$id].a += 1 | (if $eo then .[$id].a_eo += 1 else . end) | (if $xo then .[$id].a_xo += 1 else . end) else . end) | (if $q.ty == "shot-on-goal" and ($q.d.shootingPlayerId | tostring) == $id then .[$id].s += 1 | (if $eo then .[$id].s_eo += 1 else . end) | (if $xo then .[$id].s_xo += 1 else . end) else . end)))) as $A | (reduce range(0; ($Q | length)) as $i ({apA: 0, hpA: 0, apL: 0, hpL: 0}; $Q[$i] as $q | ($Q[$i + 1] // null) as $n | (if $n != null and $n.pn == $q.pn then $n.t - $q.t else 0 end) as $du | (if $q.sc[0:1] == "0" then .apA += $du | (if $q.pn == 3 and $q.asc < $q.hsc then .apL += $du else . end) else . end) | (if $q.sc[3:4] == "0" then .hpA += $du | (if $q.pn == 3 and $q.hsc < $q.asc then .hpL += $du else . end) else . end))) as $S | ([$Q[] | select(.t <= 3300)] | last) as $m | ([$Q[] | select(.ty == "goal")] | last) as $lg | {id: $g.id, d: $g.gameDate, h: $g.homeTeam.abbrev, a: $g.awayTeam.abbrev, hg: ($lg.d.homeScore // 0), ag: ($lg.d.awayScore // 0), lpt: ($g.plays | last | .periodDescriptor.periodType), m55: [$m.hsc, $m.asc], S: $S, P: [$R | to_entries[] | select(.value.pos != "G") | {p: (.key | tonumber), sd: .value.s, pos: .value.pos} + ($A[.key] // {})]}
```

Box TOI: `cat <box dir>/*.json | jq -c '.id as $id | (.playerByGameStats.homeTeam, .playerByGameStats.awayTeam) | (.forwards[], .defense[]) | [$id, .playerId, (.toi | split(":") | (.[0] | tonumber) * 60 + (.[1] | tonumber)), .plusMinus]' > box_toi.jsonl`

## Program 2: strictly prior sums (`cat box_toi.jsonl en_games.jsonl | jq -n -c '<program>' > en_feat.jsonl`)

```
(reduce inputs as $x ({toi: {}, G: []}; if ($x | type) == "array" then .toi[(($x[0] | tostring) + "_" + ($x[1] | tostring))] = $x[2] else .G += [$x] end)) as $I | $I.toi as $TOI | ($I.G | sort_by([.d, .id]) | group_by(.d)) as $D | def addo($a; $b): reduce ($b | to_entries[]) as $e ($a; .[$e.key] = ((.[$e.key] // 0) + $e.value)); def tk($g; $r): $TOI[(($g.id | tostring) + "_" + ($r.p | tostring))] // 0; def tsum($g; $sd): ($g.P | map(select(.sd == $sd))) as $ps | {Teo: ($ps | map(.eo // 0) | add), Txo: ($ps | map(.xo // 0) | add), Tev: ($ps | map(.ev // 0) | add), Ttoi: ($ps | map(tk($g; .)) | add), geo: ($ps | map(.g_eo // 0) | add), gxo: ($ps | map(.g_xo // 0) | add), seo: (if $sd == "h" then $g.S.apA else $g.S.hpA end), sxo: (if $sd == "h" then $g.S.hpA else $g.S.apA end), seoL: (if $sd == "h" then $g.S.apL else $g.S.hpL end), sxoL: (if $sd == "h" then $g.S.hpL else $g.S.apL end)}; foreach $D[] as $day ({pl: {}, tm: {}, lg: {}, out: []}; . as $st | ($day | map(. as $g | {g: $g, h: tsum($g; "h"), a: tsum($g; "a")})) as $GS | .out = [$GS[] | . as $x | $x.g as $g | $g.P[] | . as $r | (if $r.sd == "h" then $g.h else $g.a end) as $tmn | (if $r.sd == "h" then $g.a else $g.h end) as $opn | {id: $g.id, d: $g.d, p: $r.p, sd: $r.sd, tm: $tmn, opp: $opn, pos: $r.pos, lpt: $g.lpt, toi: tk($g; $r), mar: (if $r.sd == "h" then $g.hg - $g.ag else $g.ag - $g.hg end), tot: ($g.hg + $g.ag), y: {ev: ($r.ev // 0), eo: ($r.eo // 0), xo: ($r.xo // 0), eoL: ($r.eoL // 0), xoL: ($r.xoL // 0), pe: (($r.g_eo // 0) + ($r.a_eo // 0)), px: (($r.g_xo // 0) + ($r.a_xo // 0)), ge: ($r.g_eo // 0), se: ($r.s_eo // 0), sx: ($r.s_xo // 0), pts: (($r.g // 0) + ($r.a // 0)), s: ($r.s // 0)}, tg: (if $r.sd == "h" then $x.h else $x.a end), A: ($st.pl[($r.p | tostring)] // null), TA: ($st.tm[$tmn] // null), OA: ($st.tm[$opn] // null), LG: $st.lg}] | reduce $GS[] as $x (.; $x.g as $g | (reduce $g.P[] as $r (.; ($r.p | tostring) as $k | (if $r.sd == "h" then $x.h else $x.a end) as $t | .pl[$k] = addo(.pl[$k] // {}; {n: 1, toi: tk($g; $r), ev: ($r.ev // 0), eo: ($r.eo // 0), xo: ($r.xo // 0), eoL: ($r.eoL // 0), xoL: ($r.xoL // 0), pe: (($r.g_eo // 0) + ($r.a_eo // 0)), px: (($r.g_xo // 0) + ($r.a_xo // 0)), se: ($r.s_eo // 0), sx: ($r.s_xo // 0), pts: (($r.g // 0) + ($r.a // 0)), s: ($r.s // 0), teo: $t.Teo, txo: $t.Txo, tev: $t.Tev, ttoi: $t.Ttoi, tseo: $t.seo, tsxo: $t.sxo}))) | .tm[$g.h] = addo(.tm[$g.h] // {}; {n: 1, seo: $x.h.seo, sxo: $x.h.sxo, seoL: $x.h.seoL, sxoL: $x.h.sxoL, geo: $x.h.geo, gxo: $x.h.gxo, gea: $x.a.geo, gxa: $x.a.gxo, gf: $g.hg, ga: $g.ag}) | .tm[$g.a] = addo(.tm[$g.a] // {}; {n: 1, seo: $x.a.seo, sxo: $x.a.sxo, seoL: $x.a.seoL, sxoL: $x.a.sxoL, geo: $x.a.geo, gxo: $x.a.gxo, gea: $x.h.geo, gxa: $x.h.gxo, gf: $g.ag, ga: $g.hg}) | .lg = addo(.lg; {n: 2, seo: ($x.h.seo + $x.a.seo), seoL: ($x.h.seoL + $x.a.seoL), geo: ($x.h.geo + $x.a.geo), gxo: ($x.h.gxo + $x.a.gxo), teo: ($x.h.Teo + $x.a.Teo), txo: ($x.h.Txo + $x.a.Txo), tev: ($x.h.Tev + $x.a.Tev), gf: ($g.hg + $g.ag)})); .out[])
```

## Program 3: indices and out-of-sample tercile labels (`jq -s -c '<program>' en_feat.jsonl > en_lab.jsonl`)

```
def q($a; $p): ($a | sort) as $s | $s[(($s | length) * $p | floor)]; def ft: . as $r | $r.A as $A | $r.TA as $T | $r.OA as $O | $r.LG as $L | ($A.ev / $A.tev) as $evsh | ($A.toi / $A.ttoi) as $toish | (((($A.eo + 20 * $evsh) / ($A.teo + 20)) / $evsh)) as $reo | (((($A.xo + 20 * $evsh) / ($A.txo + 20)) / $evsh)) as $rxo | ($L.seo / $L.n) as $ls | (($T.seo + 10 * $ls) / ($T.n + 10)) as $tseo | (($O.sxo + 10 * $ls) / ($O.n + 10)) as $osxo | (($T.sxo + 10 * $ls) / ($T.n + 10)) as $tsxo | (($O.seo + 10 * $ls) / ($O.n + 10)) as $oseo | ($tseo * $osxo / ($ls * $ls)) as $ceo | ($tsxo * $oseo / ($ls * $ls)) as $cxo | {evsh: $evsh, toish: $toish, reo: $reo, rxo: $rxo, ceo: $ceo, cxo: $cxo, xeo: ($reo * $ceo), xxo: ($rxo * $cxo), sdif: ((($T.gf - $T.ga) / ($T.n + 10)) - (($O.gf - $O.ga) / ($O.n + 10))), eos: (([1, 5 * $toish * $reo] | min) * $A.tseo / $A.n), xos: (([1, 6 * $toish * $rxo] | min) * $A.tsxo / $A.n), Fp: (1 + 0.0454 * $reo * ($ceo - 1) + 0.0339 * $rxo * ($cxo - 1)), Fs: (1 + 0.0061 * $reo * ($ceo - 1) + 0.0256 * $rxo * ($cxo - 1))} | . + {ents: (.eos / ($A.toi / $A.n)), xnts: (.xos / ($A.toi / $A.n))}; [.[] | select(.A != null and .A.n >= 10 and .A.tev > 0 and .A.ttoi > 0 and .A.ev > 0 and .TA != null and .OA != null and .TA.n >= 5 and .OA.n >= 5) | {id, d, p, sd, tm, opp, pos, lpt, toi, mar, tot, n: .A.n, y, tg: {seo: .tg.seo, sxo: .tg.sxo, geo: .tg.geo, gxo: .tg.gxo}, f: ft}] as $E | [["2026-10-18","2026-11-01","2026-11-15"], ["2026-11-01","2026-11-15","2026-11-29"], ["2026-11-15","2026-11-29","2026-12-11"], ["2026-11-27","2026-12-11","2026-12-23"]] as $F | range(0; 4) as $k | $F[$k] as $w | [$E[] | select(.d >= $w[0] and .d < $w[1])] as $prior | (reduce ("reo","rxo","ceo","cxo","xeo","xxo","Fp","Fs","sdif") as $nm ({}; .[$nm] = [q($prior | map(.f[$nm]); 1/3), q($prior | map(.f[$nm]); 2/3)])) as $C | $E[] | select(.d >= $w[1] and .d < $w[2]) | . as $r | . + {fold: $k, cuts: (if $r.p == $E[0].p then $C else null end), t: (reduce ("reo","rxo","ceo","cxo","xeo","xxo","Fp","Fs","sdif") as $nm ({}; .[$nm] = (if $r.f[$nm] < $C[$nm][0] then 0 elif $r.f[$nm] < $C[$nm][1] then 1 else 2 end)))}
```

## Program 4: production join and rung legs

Join (`cat en_lab.jsonl ../CLA-068_scripts/joined.jsonl | jq -n -c '<program>' > en_prod.jsonl`):

```
[limit(12217; inputs)] as $L | (reduce $L[] as $r ({}; .[(($r.id | tostring) + "_" + ($r.p | tostring))] = $r)) as $M | inputs | select(.sp != null) | . as $j | $M[(($j.id | tostring) + "_" + ($j.p | tostring))] as $r | select($r != null) | {id: $j.id, d: $r.d, p: $j.p, nm: $j.nm, pos: $r.pos, tm: $r.tm, opp: $r.opp, fold: $r.fold, s: $j.s, pts: $j.pts, sm: $j.sm, pm: $j.pm, sp: $j.sp, pp: $j.pp, f: $r.f, t: $r.t, y: $r.y}
```

Legs (`jq -c '<program>' en_prod.jsonl > en_legs.jsonl`):

```
def tilt($pmf; $F): ([range(0; ($pmf | length)) as $x | $pmf[$x] * pow($F; $x)]) as $w | ($w | add) as $z | $w | map(. / $z); def tl($pmf; $k): ($pmf[$k:] | add); . as $r | (["s", $r.sp, $r.f.Fs, $r.s, 5], ["p", $r.pp, $r.f.Fp, $r.pts, 3]) as $m | ($m[1] | add) as $tot | ($m[1] | map(. / $tot)) as $pmf | tilt($pmf; $m[2]) as $t1 | tilt($pmf; 1 + 3 * ($m[2] - 1)) as $t3 | range(1; $m[4] + 1) as $k | {d: $r.d, fold: $r.fold, id: $r.id, p: $r.p, pos: $r.pos, mk: $m[0], k: $k, py: tl($pmf; $k), pt: tl($t1; $k), pt3: tl($t3; $k), hy: (if $m[3] >= $k then 1 else 0 end), F: $m[2], tF: (if $m[0] == "s" then $r.t.Fs else $r.t.Fp end), txeo: $r.t.xeo, txxo: $r.t.xxo, treo: $r.t.reo, trxo: $r.t.rxo, tceo: $r.t.ceo, tcxo: $r.t.cxo, tsd: $r.t.sdif, ye: (if $m[0] == "s" then ($r.y.se + $r.y.sx) else ($r.y.pe + $r.y.px) end)}
```

The oracle file uses the same leg program on the `en_lab` + `joined` join with `Fp = 1 + 0.0454 * reo * (tg.seo / 30.5 - 1) + 0.0339 * rxo * (tg.sxo / 30.5 - 1)` (and the SOG constants for `Fs`).

## Analysis passes

All are `jq -s -c` group-bys over the files above with the conventions listed; outputs are the `res_T*.json` files.

- **Real Kalshi legs:** `cat en_prod.jsonl ../CLA-150_scripts/kl150.jsonl | jq -n -c` with a lookup keyed `d + "_" + (name | ascii_downcase | gsub("[^a-z]"; ""))`.
- **Placed legs:** `grep -h` the NHL rows of `legs_all.jsonl`, join to `../CLA-089_scripts/nhl_pg.jsonl` on date + name. Threshold = last segment of the ticker. In goals and assists rows the `player` field reads `Name: 2+` and `line` is null, so take the name before the colon.
- **Moneyline:** `../CLA-073_scripts/nhl_espn_odds.jsonl` rows with `st == "STATUS_SCHEDULED"`, `det` parsed as favourite and price, team codes `LA`, `NJ`, `SJ`, `TB`, `UTAH` mapped, joined on teams with a one-day date window.
- **Games:** one home row per game from `en_feat.jsonl`; `xsec = (TA.seo + TA.sxo + OA.seo + OA.sxo + 40*ls) / (TA.n + OA.n + 20)`; `xeng` the same with empty-net goals for and against; tercile cuts from games on earlier dates (40+ needed).
