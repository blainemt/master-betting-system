# CLA-503 scripts: cross-sport transfer of QB scramble × man coverage

Every program was pasted inline as one line of `jq` from `/workspace/master-betting` (the runner refuses `python3`, `duckdb` and `jq -f`). Paths are relative to the repo root; `S=research/claude_architect/reports/CLA-503_scripts` below is shorthand only (the runner refuses shell variables in redirects, so write absolute paths).

## Shared definitions (prepend to P3, P5, P8, P13)

```
def ms(f): (map(f)) as $v | ($v|add/length) as $m | [$m, ($v|map((.-$m)*(.-$m))|add/length|sqrt)];
def inv: . as $A | ($A|length) as $n | [range(0;$n) as $i | $A[$i] + [range(0;$n) as $j | if $i==$j then 1 else 0 end]] | reduce range(0;$n) as $i (.; . as $m | ($m[$i][$i]) as $p | ($m[$i]|map(./$p)) as $ri | [range(0;$n) as $q | if $q==$i then $ri else ($m[$q][$i]) as $f | [range(0; $ri|length) as $j | $m[$q][$j] - $f*$ri[$j]] end]) | map(.[$n:]);
def fit: . as $D | ($D[0].x|length) as $k | [range(0;$k) as $i | [range(0;$k) as $j | ($D|map(.x[$i]*.x[$j])|add)]] as $XX | [range(0;$k) as $i | ($D|map(.x[$i]*.yv)|add)] as $XY | ($XX|inv) as $I | [range(0;$k) as $i | [range(0;$k) as $j | $I[$i][$j]*$XY[$j]]|add] as $b | ($D|map(. + {e: (.yv - ([range(0;$k) as $j | .x[$j]*$b[$j]]|add))})) as $E | ($E|group_by(.c)|map(. as $g | [range(0;$k) as $i | ($g|map(.x[$i]*.e)|add)])) as $S | [range(0;$k) as $i | [range(0;$k) as $j | ($S|map(.[$i]*.[$j])|add)]] as $M | [range(0;$k) as $i | [range(0;$k) as $j | [range(0;$k) as $a | [range(0;$k) as $c | $I[$i][$a]*$M[$a][$c]*$I[$c][$j]]|add]|add]] as $V | {n:($D|length), cl:($S|length), b:$b, se:[range(0;$k) as $i | $V[$i][$i]|sqrt], z:[range(0;$k) as $i | $b[$i]/($V[$i][$i]|sqrt)]};
```

Rows carry `.x` (design row, first element 1), `.yv` (outcome) and `.c` (cluster key). `fit` returns OLS coefficients with the cluster sandwich `(X'X)^-1 (Σ_c s_c s_c') (X'X)^-1` (no small-sample factor). Gauss-Jordan has no pivoting; that is fine for standardised designs.

## P1 NBA defence-game allowance → `nba_def_games.jsonl`

```
jq -c '. as $g | select(.status=="STATUS_FINAL") | ($g.players | group_by(.t) | map({key:.[0].t, value:(map(.drv)|add)}) | from_entries) as $DV | .teams[] | . as $t | ($g.teams | map(select(.a != $t.a)) | first) as $o | {date:$g.date, gid:$g.id, def:$t.a, off:$o.a, rim_al:$o.rim, drv_al:($DV[$o.a] // null), fga_al:$o.pfga}' research/claude_architect/reports/CLA-067_scripts/pg.jsonl
```

## P2 NBA panel → `nba_panel.jsonl`

```
cat S/nba_def_games.jsonl research/claude_architect/reports/CLA-067_scripts/feat.jsonl | jq -c -n 'reduce inputs as $r ({D:{}, F:[]}; if ($r|has("rim_al")) then .D[$r.def] += [$r] else .F += [$r] end) | .D as $D | .F[] | . as $f | (($D[$f.o] // []) | map(select(.date < $f.date and .drv_al != null))) as $p | select(($p|length) >= 5) | {date, gid, id, n, t, o, st, amin, pm, mu:.mu.pts, y:.y.pts, rim36:.f.rim36, drive36:.f.drive36, uast:.f.uast, on:($p|length), orim:(($p|map(.rim_al)|add)/($p|map(.fga_al)|add)), orimpg:(($p|map(.rim_al)|add)/($p|length)), odrv:(($p|map(.drv_al)|add)/($p|length))}'
```

## P3 NBA process fits → `res_nba_ols.jsonl`

Shared defs, then:
```
map(select(.mu >= 8)) as $R | ($R|ms(.rim36)) as $A1 | ($R|ms(.orim)) as $A2 | ($R|ms(.drive36)) as $B1 | ($R|ms(.odrv)) as $B2 | ($R|map(. + {c:.date, yv:(.y - .mu), xr:[1, ((.rim36-$A1[0])/$A1[1]), ((.orim-$A2[0])/$A2[1])], xd:[1, ((.drive36-$B1[0])/$B1[1]), ((.odrv-$B2[0])/$B2[1])]} | . + {xr:(.xr + [.xr[1]*.xr[2]]), xd:(.xd + [.xd[1]*.xd[2]])})) as $P | [ {k:"rim_all"} + ($P|map(. + {x:.xr})|fit), ... same for rim_pre (date < 2026-12-01), rim_dec, drv_all, drv_pre, drv_dec ] | .[]
```
(run with `jq -s -c` on `nba_panel.jsonl`).

## P4 NBA real-leg join → `nba_legs_join.jsonl`

```
cat S/nba_panel.jsonl research/claude_architect/reports/CLA-053_scripts/nba_panel_box.jsonl | jq -c -n 'def nm: ascii_downcase | gsub("[^a-z]";""); reduce inputs as $r ({P:{}, L:[]}; if ($r|has("orim")) then .P[$r.gid + "|" + ($r.n|nm)] = $r elif ($r.market == "player_points" and $r.bid != null and $r.ask != null) then .L += [$r] else . end) | .P as $P | .L[] | . as $l | ($P[$l.gid + "|" + ($l.player|nm)]) as $f | select($f != null) | ((($l.bid + $l.ask)/2)) as $mid | {dt:$l.dt, gid:$l.gid, player:$l.player, thr:$l.thr, side:$l.side, ticker:$l.ticker, mid:$mid, width:($l.ask - $l.bid), hit:$l.hit, pov:(if $l.side=="yes" then $mid else 1 - $mid end), yov:(if $l.side=="yes" then $l.hit else 1 - $l.hit end), mu:$f.mu, rim36:$f.rim36, drive36:$f.drive36, orim:$f.orim, odrv:$f.odrv, y:$f.y}'
```

## P5 NBA vs mid → `res_nba_legs_ols.jsonl`

Shared defs; standardise `rim36`, `orim`, `drive36`, `odrv` over the joined legs; `yv = yov − pov`; `c = gid`; fits for all legs, YES only, and `pov >= 0.85`.

## P6 NBA cells → `res_nba_cells.jsonl`

`cell($nm)`: n, distinct games, mean `yov`, mean `pov`, diff, game-clustered SE `sqrt(Σ_g (Σ (yov − pov))²)/n`, Brier of the mid. Groups: HH/HL/LH/LL at ±0.43 SD on `pov >= 0.85`; YES at 85%+; NO ceilings (`side == "no"` and `pov <= 0.15`); tails (`pov < 0.4`).

## P7 NBA walk-forward → `res_nba_wf_brier.json`

Train `dt < 2026-12-15`, test the rest. One-regressor OLS of `yov − pov` on `w = z_s·z_a`; test Brier of `clamp(pov + b0 + b1 w)` and `clamp(pov + b1 w)` against the mid, overall and at 85%+.

## P8 NCAAB → `res_ncaab_ols.json`, `res_ncaab_tails.jsonl`

Input `research/claude_architect/reports/CLA-061_scripts/feat.jsonl`; games with `F.g >= 5`, `D.g >= 5`. Team rows: fav `{own: F.ftr, opp: D.dftr, opp3: D.d3, pts: 2*FB.fgm + FB.tpm + FB.ftm, imp: (ou + sp)/2}` and dog mirrored with `(ou − sp)/2`; cluster `id`. Fits on realised FTr (`fta/fga`), `pts − imp`, and the zone proxy. Tails: `gi = z(F.ftr)·z(D.dftr) + z(D.ftr)·z(F.dftr)`; tercile cuts on `gi`; over/under 15 and within-10 rates on `tres`.

## P9 NCAAF sack attribution → `cfb_qb_sacks.jsonl`

```
cat data/raw/cfb/summary/4*[0-9].json | jq -c '. as $s | {id:.header.id, d:.header.competitions[0].date, c:[.header.competitions[0].competitors[] | {id:.team.id, a:.team.abbreviation, s:(.score|tonumber? // null)}], plays:[.drives.previous[]?.plays[]? | (.text // "")]} | . as $g | {id, d, c, qb:[$s.boxscore.players[]? | . as $t | (($t.statistics[]? | select(.name=="passing") | .athletes | map({n:.athlete.displayName, att:(.stats[0]|split("/")[1]|tonumber? // 0)}) | max_by(.att)) // null) as $pa | select($pa != null) | ($pa.n | split(" ") | ((.[0][0:1]) + "." + (last))) as $ab | ([$t.statistics[]? | select(.name=="rushing") | .athletes[] | select(.athlete.displayName == $pa.n) | {car:(.stats[0]|tonumber? // 0), yds:(.stats[1]|tonumber? // 0)}] | first // {car:0,yds:0}) as $ru | ([$g.plays[] | select(contains($ab + " sacked"))]) as $sk | {tid:$t.team.id, qb:$pa.n, ab:$ab, att:$pa.att, car:$ru.car, yds:$ru.yds, sk:($sk|length), skyd:([$sk[] | ([capture("loss of (?<y>[0-9]+) yard")]|first|.y // "0"|tonumber)]|add // 0)}]}'
```
`cfb_qb_games.jsonl` is the first attempt (full-name match; it found 0 sacks, and its `nscr` field shows that 0 plays contain "scramble").

## P10 NCAAF mobility → `res_ncaaf_mobility.json`

`cfb_ou.jsonl = jq -c '{ev:.event, ou:(.odds[0].overUnder // null)}' data/raw/cfb/games.jsonl`. Games sorted by kickoff; per team, a history of `{d, ns: yds + skyd}`; as-of mean over earlier kickoffs; rows with 2+ prior games; Pearson r with the realised value; cuts at the 1/3 and 2/3 quantiles (20 and 43 yards); within-14 rate of `|tot − ou|` for both-top, both-bottom and mixed games.

## P11 NHL rush shots → `nhl_rush_games.jsonl`

```
cat research/nhl/cos050_cos051_2026-12-22/phys/pbp/*.json | jq -c 'def secs: split(":") | (.[0]|tonumber)*60 + (.[1]|tonumber); . as $g | [.homeTeam.id, .awayTeam.id] as $ids | {(.homeTeam.id|tostring): .homeTeam.abbrev, (.awayTeam.id|tostring): .awayTeam.abbrev} as $AB | [.plays[] | select(.typeDescKey != "stoppage" and .typeDescKey != "period-start" and .typeDescKey != "period-end" and .typeDescKey != "delayed-penalty") | {t:.typeDescKey, per:.periodDescriptor.number, s:(.timeInPeriod|secs), z:.details.zoneCode, own:.details.eventOwnerTeamId, sh:(.details.shootingPlayerId // .details.scoringPlayerId)}] as $E | [range(1; $E|length) as $i | $E[$i] as $e | select(($e.t == "shot-on-goal" or $e.t == "goal") and $e.sh != null and $e.per <= 3) | $E[$i-1] as $p | {tm:$e.own, sh:$e.sh, rush:(($p.per == $e.per) and ($e.s - $p.s <= 4) and (if $p.own == $e.own then ($p.z == "N" or $p.z == "D") else ($p.z == "N" or $p.z == "O") end))}] as $S | {id:$g.id, d:$g.gameDate, teams:[$ids[] as $t | {tid:$t, ab:$AB[$t|tostring], sog:($S|map(select(.tm==$t))|length), rush:($S|map(select(.tm==$t and .rush))|length)}], pl:($S|group_by(.sh)|map({p:.[0].sh, tm:.[0].tm, sog:length, rush:(map(select(.rush))|length)}))}'
```

## P12 NHL panel → `nhl_panel.jsonl`

`cat nhl_rush_games.jsonl CLA-068_scripts/joined.jsonl | jq -c -n`: index games by id; player history from `pl` on earlier dates (team = last prior team); opponent = the other team in the target game; opponent history of rush SOG allowed on earlier dates; keep rows with 15+ prior player SOG and 8+ opponent games; `mu = Σ k·sp[k]`, `p2/p3/p4 = Σ sp[k≥2/3/4]`.

## P13 NHL fits → `res_nhl_ols.jsonl`, `res_nhl_wf_brier.json`

Shared defs; z of `prs` and `oa`; cluster `d`; outcomes `s − mu`, `1[s≥2] − p2` on `p2 >= 0.70`, `1[s≥3] − p3` on `p3 >= 0.70`, `1[s≥4] − p4`. Walk-forward split at `2026-11-20`. Persistence: team-game rows with 8+ prior games, Pearson r of the as-of mean rush allowed against the next game's value (r 0.008, n 944).

## Holdout check

Max dates: NBA 2026-12-25, NCAAB 2026-12-23, NHL 2026-12-21, NCAAF `2026-12-27T00:30Z` (Dec 26 PT). No Dec 27+ PT game is in any output.
