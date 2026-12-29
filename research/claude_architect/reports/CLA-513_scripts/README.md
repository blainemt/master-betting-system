# CLA-513 scripts: cross-sport transfer of NBA-05 (opponent corner / above-the-break 3 allowance)

Every number in the report came from inline `jq` run from `/workspace/master-betting` (the parallel runner refuses `python3`, `duckdb` and `jq -f`). `nhl_point_allowance.py` is a port of P1–P2 that has **never been executed**; run `--selftest` and `--golden` before trusting it.

Holdout: NHL games end 2026-12-22 (panel rows end 2026-12-21), NFL plays are filtered to kickoff `< 2026-12-27T08:00Z` (last kept kickoff 2026-12-27T01:00Z = Dec 26 PT), NCAAB rows `day < 2026-12-27` (last 2026-12-23). One inspection call printed the first drive of a Dec 27 NFL file (`espn_nfl_401873151.json`, kickoff 18:00Z) before the filter existed; no outcome from it entered any table.

## Files

| File | Rows | What |
|---|---|---|
| `nhl_zone_games.jsonl` | 600 | Per NHL game (2026-09-29 to 12-22): roster `R`, team SOG by zone `T` (c ≤25 ft, m 25–45, f >45 from the net), per-shooter zone counts `P`. SOG + goals, shootout excluded. |
| `nhl_panel513.jsonl` | 9,786 | CLA-068 `joined.jsonl` player-games (production v3 SOG pmf) with strictly-prior zone features: `lf`, `lz`, `tilt`, `lpf`, `lpc`, `wf`, `wc`, `psog`, `og`, `opp`; `p1..p4` tails and `mu` from the pmf. |
| `res_nhl_persist.json` | | Defence/offence zone-share persistence (as-of next game and split half). |
| `res_nhl_ols513.json` | | Date-clustered OLS of outcome − pmf on z(lf) and z(tilt) or z(lpf). |
| `res_nhl_wf513.jsonl` | 9 specs | Walk-forward (train d < 2026-11-20) offsets, Brier/MSE/log loss. |
| `res_nhl_robust513.jsonl` | | D-men splits: opponent at home/away, Oct–Nov vs Dec, own point share, full-sample terciles. |
| `res_nhl_dcells_oos513.json` | | D-men test-period cells with train tercile cuts (−0.059, +0.061). |
| `nhl_zone_games_ev.jsonl`, `nhl_ev_feat513.jsonl`, `res_nhl_ev513.json` | 600 / 12,843 | Same extract restricted to 5v5 (`situationCode == "1551"`); as-of `lfe`/`lpfe` keyed `id|p`; D-men fits on the 5v5 index (z 3.92 on SOG − mu). |
| `nfl_targets513.jsonl` | 6,072 | NFL targets with direction (short/deep × left/middle/right), receiver, completion, yards, penalty flag; 95 games Oct 23–Dec 26. |
| `res_nfl_persist513.json`, `res_nfl_proc513.json` | | NFL defence direction persistence; receiver deep-profile × opponent deep-allowance fit. |
| `res_ncaab513.json` | | NCAAB 3PA-rate link, total-tail and margin-tail cells by game 3PA index (CLA-061 `feat.jsonl`). |
| `nhl_point_allowance.py` | | Python port + shadow-row writer (`cla513.nhl_dpoint.v1`). Never run. |

## P1 NHL zone extract

```
cat research/nhl/cos050_cos051_2026-12-22/phys/pbp/*.json | jq -c '. as $g | (reduce .rosterSpots[] as $r ({}; .[$r.playerId|tostring] = {t:$r.teamId, pos:$r.positionCode})) as $R | [.plays[] | select((.typeDescKey=="shot-on-goal" or .typeDescKey=="goal") and .periodDescriptor.periodType != "SO" and .details.xCoord != null) | (.details.shootingPlayerId // .details.scoringPlayerId) as $sh | (((89 - (.details.xCoord|fabs)) as $dx | (($dx*$dx) + (.details.yCoord*.details.yCoord)) | sqrt)) as $ds | {tm:.details.eventOwnerTeamId, sh:$sh, z:(if $ds <= 25 then "c" elif $ds <= 45 then "m" else "f" end), ev:(.situationCode == "1551")}] as $S | {id:$g.id, d:$g.gameDate, h:$g.homeTeam.id, a:$g.awayTeam.id, ha:$g.homeTeam.abbrev, aa:$g.awayTeam.abbrev, R:$R, T:[[$g.homeTeam.id, $g.awayTeam.id][] as $t | {t:$t, c:($S|map(select(.tm==$t and .z=="c"))|length), m:($S|map(select(.tm==$t and .z=="m"))|length), f:($S|map(select(.tm==$t and .z=="f"))|length)}], P:($S|map(select(.sh != null))|group_by(.sh)|map({p:.[0].sh, t:.[0].tm, c:(map(select(.z=="c"))|length), m:(map(select(.z=="m"))|length), f:(map(select(.z=="f"))|length)}))}' > CLA-513_scripts/nhl_zone_games.jsonl
```
Golden: 600 games; zone totals c 12,930, m 11,368, f 8,650.

## P2 NHL as-of panel

State is built day by day; features for a date use only games of earlier dates.
```
cat CLA-513_scripts/nhl_zone_games.jsonl CLA-068_scripts/joined.jsonl | jq -c -n 'def tot: .c+.m+.f; def add3(a;b): {c:(a.c+b.c), m:(a.m+b.m), f:(a.f+b.f), g:((a.g//0)+1)}; reduce inputs as $r ({G:[], J:[]}; if ($r|has("T")) then .G += [$r] else .J += [$r] end) | .J as $J | (.G|sort_by(.d)|group_by(.d)) as $DG | (reduce $DG[] as $day ({P:{}, D:{}, L:{c:0,m:0,f:0,g:0}, O:{}}; . as $st | (reduce $day[] as $g ($st; . as $s2 | reduce ($g.R|to_entries[]) as $e ($s2; ($e.value.t) as $t | (if $t == $g.h then $g.a else $g.h end) as $o | ($st.P[$e.key]) as $pp | ($st.D[$o|tostring]) as $dd | if ($pp != null and $dd != null and ($pp|tot) >= 15 and $dd.g >= 8 and $st.L.g > 0) then ($st.L) as $L | ($L|tot) as $Lt | {c:(($pp.c + 10*$L.c/$Lt)/(($pp|tot)+10)), m:(($pp.m + 10*$L.m/$Lt)/(($pp|tot)+10)), f:(($pp.f + 10*$L.f/$Lt)/(($pp|tot)+10))} as $w | {c:(($dd.c/$dd.g)/($L.c/$L.g)), m:(($dd.m/$dd.g)/($L.m/$L.g)), f:(($dd.f/$dd.g)/($L.f/$L.g))} as $ix | ((($dd|tot)/$dd.g)/($Lt/$L.g)) as $fl | .O[($g.id|tostring) + "|" + $e.key] = {lf:($fl|log), lz:(($w.c*$ix.c + $w.m*$ix.m + $w.f*$ix.f)|log), wf:$w.f, wc:$w.c, lpf:($ix.f|log), lpc:($ix.c|log), psog:($pp|tot), og:$dd.g, opp:$o} else . end))) as $s3 | reduce $day[] as $g ($s3; . as $s4 | reduce $g.T[] as $x ($s4; ($g.T|map(select(.t != $x.t))|first) as $y | .D[$y.t|tostring] = add3((.D[$y.t|tostring] // {c:0,m:0,f:0,g:0}); $x) | .L = {c:(.L.c+$x.c), m:(.L.m+$x.m), f:(.L.f+$x.f), g:(.L.g+1)}) | reduce $g.P[] as $q (.; .P[$q.p|tostring] = add3((.P[$q.p|tostring] // {c:0,m:0,f:0,g:0}); $q)))) | .O) as $O | $J[] | . as $j | ($O[($j.id|tostring) + "|" + ($j.p|tostring)]) as $f | select($f != null) | {d, id, p, nm, pos, s, p1:(1 - .sp[0]), p2:(1 - .sp[0] - .sp[1]), p3:(1 - .sp[0] - .sp[1] - .sp[2]), p4:(1 - .sp[0] - .sp[1] - .sp[2] - .sp[3]), mu:([range(0; .sp|length) as $k | $k * .sp[$k]]|add)} + $f + {tilt:($f.lz - $f.lf)}' > CLA-513_scripts/nhl_panel513.jsonl
```
Golden: 9,786 rows (2,975 D). Jamie Drysdale, game 2026020152 (2026-10-21): `lpf −0.103595`, `lf −0.060043`, `wf 0.539478`, `tilt −0.032744`, `psog 15`, `og 9`, `opp 7`.

## P3–P6 NHL fits

Shared `inv`/`fit` (OLS + date-cluster sandwich) are copied from `CLA-503_scripts/README.md`. Designs: `[1, z(lf), z(tilt)]` (all, F) and `[1, z(lf), z(lpf)]` (D). Outcomes `s − mu`, `1[s≥k] − p_k`. Walk-forward: standardise on train (d < 2026-11-20), fit `[1, z]` on train, score test with `p + b0 + b1·z`, `p + b1·z`, `p + b0` (clamped to [0.001, 0.999] for probabilities). Test cells use train tercile cuts on `lpf` among D rows: −0.059 and +0.061; SE is date-clustered `sqrt(Σ_d (Σ (y − p))²)/n`.

## P7–P8 NFL

Extract: ESPN play text matching `pass (incomplete )?(short|deep) (left|middle|right)`, receiver after `to`/`intended for`, yards from `for N yard`, de-duplicated by play id. Persistence: team-games with ≥3 prior games; split half by game index parity. Receiver fit: receiver-games with ≥2 prior games and ≥10 prior targets, opponent ≥2 prior games; outcome yards (targets) minus the receiver's prior mean; design `[1, z(opp targets/g), z(receiver deep share, shrunk 5), z(log opp deep share ratio), product]`, clustered by game.

## P9 NCAAB

`CLA-061_scripts/feat.jsonl`, games with `F.g ≥ 5`, `D.g ≥ 5`, `day < 2026-12-27`, box FGA present (1,232 games). Link: realised 3PA/FGA on own `r3` and opponent `d3`. Game index `g3 = F.r3 + D.d3 + D.r3 + F.d3`; terciles of `g3`; `tres = total − close`, `mres` = margin residual vs close spread.
