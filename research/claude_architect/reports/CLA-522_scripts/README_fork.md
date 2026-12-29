# CLA-522 fork: MLB, NFL, NCAAF scorer-bias passes

Run by the fork on 2026-12-28 between 00:34 and about 00:47 PT. Every program was a single-line inline `jq` call (python3 and duckdb are refused in this runner). No SQLite, `-wal`/`-shm` or network source was opened. NFL and NCAAF rows dated 2026-12-27 or later are excluded. MLB data is 2023–2025, so the sealed holdout is not affected.

## Files

| File | Rows | What |
|---|---|---|
| `mlb_games.jsonl` | 7,303 (7,289 unique `pk`) | MLB regular-season Final games 2023–2025 from `research/freebuff_runs/fbq530_work/raw/sched_20*.json`, with venue, home and away team, runs, hits and errors from the line score |
| `mlb_res_persistence.json` | — | venue-season metrics; correlation from season t to t+1 |
| `mlb_res_walkforward.json` | — | prior-season shrunk venue factor (K=81) regressed on next-season game values, with venue-clustered SE |
| `nfl_tg.jsonl` | 3,686 | NFL REG team-games 2020–2026: defensive solo tackles (`so`), tackle assists (`as`), tackles with assist (`wa`), summed from the nflverse weekly CSVs |
| `nfl_games_slim.jsonl` | 2,143 | REG games 2019–2026 from `data/raw/nfl_games.csv` (home and away team, `location`, roof, stadium id) |
| `nfl_game_tk.jsonl` | 1,843 | the game table: home and visiting defensive tackles, assists, and each offence's plays (from `CLA-509_scripts/nfl_def.jsonl` team rows); `gameday` before 2026-12-27 |
| `nfl_res_persistence.json`, `nfl_res_walkforward.json`, `nfl_res_crewcorr.json`, `nfl_res_crewcorr_by_season.json` | — | results |
| `cfb_tk.jsonl` | 313 | NCAAF games (2026-10-27 to 2026-12-26) from `data/raw/cfb/summary/*[0-9].json`: each team's defensive TOT and SOLO sums and opponent plays (rush attempts plus pass attempts) |
| `cfb_res_tilt.json` | — | home-minus-away tilt and the within-game crew correlation |

Conventions:
- **MLB:** `linescore.teams.home.errors` counts errors committed by the home team's fielders. That is the standard R-H-E line convention; this file has no play-level data to cross-check it. So `ae` is the visiting fielders' errors, charged by the home official scorer.
- **NFL:** combined tackles = `def_tackles_solo` + `def_tackle_assists`. Assisted share = assists / combined. One credit per assisting player.
- **NCAAF:** assisted share = (TOT − SOLO) / TOT.

## Programs (exact bodies as run)

### F1 MLB extract
```
cat /workspace/master-betting/research/freebuff_runs/fbq530_work/raw/sched_2023.json /workspace/master-betting/research/freebuff_runs/fbq530_work/raw/sched_2024.json /workspace/master-betting/research/freebuff_runs/fbq530_work/raw/sched_2025.json | jq -c '.dates[].games[] | select(.gameType == "R" and .status.abstractGameState == "Final" and .linescore.teams.home.hits != null) | {pk:.gamePk, y:(.season|tonumber), d:.officialDate, v:.venue.id, vn:.venue.name, h:.teams.home.team.id, a:.teams.away.team.id, hr:.linescore.teams.home.runs, ar:.linescore.teams.away.runs, hh:.linescore.teams.home.hits, ah:.linescore.teams.away.hits, he:.linescore.teams.home.errors, ae:.linescore.teams.away.errors, inn:(.linescore.currentInning // 9)}' > mlb_games.jsonl
```

### F2 MLB persistence → `mlb_res_persistence.json`
```
jq -s -c 'def corr(f; g): (map(f)|add/length) as $mx | (map(g)|add/length) as $my | (map((f - $mx)*(g - $my))|add) / (((map((f - $mx)|.*.)|add) * (map((g - $my)|.*.)|add))|sqrt); unique_by(.pk) as $G | ($G | group_by(.y) | map({y:.[0].y, rd:(reduce .[] as $g ({}; .[($g.a|tostring)] += [$g.ae]) | with_entries(.value |= (add/length)))}) | reduce .[] as $x ({}; .[($x.y|tostring)] = $x.rd)) as $ROAD | ($G | group_by([.y,.v]) | map(select(length >= 30)) | map((.[0].h|tostring) as $ht | {y:.[0].y, v:.[0].v, vn:.[0].vn, n:length, ht:$ht, e:(map(.he + .ae)|add/length), esh:((map(.he + .ae)|add)/(map(.he + .ae + .hh + .ah)|add)), ve:(map(.ae)|add/length), hfe:(map(.he)|add/length), tilt:(map(.he - .ae)|add/length), hits:(map(.hh + .ah)|add/length), hroad:$ROAD[(.[0].y|tostring)][$ht]} | . + {hfe_adj:(.hfe - .hroad)})) as $VS | ($VS | reduce .[] as $r ({}; .[($r.v|tostring) + "_" + ($r.y|tostring)] = $r)) as $L | [2023, 2024] | map(. as $y | [$VS[] | select(.y == $y) | . as $a | $L[(.v|tostring) + "_" + (($y+1)|tostring)] as $b | select($b != null) | {a:$a, b:$b}] as $P | {pair:("\($y)->\($y+1)"), n:($P|length), e:($P|corr(.a.e; .b.e)), esh:($P|corr(.a.esh; .b.esh)), visitor_err:($P|corr(.a.ve; .b.ve)), home_fielder_err:($P|corr(.a.hfe; .b.hfe)), home_fielder_minus_own_road:($P|corr(.a.hfe_adj; .b.hfe_adj)), tilt:($P|corr(.a.tilt; .b.tilt)), hits:($P|corr(.a.hits; .b.hits)), home_road_err_same_team:($P|corr(.a.hroad; .b.hroad))}) | {pers:., venue_seasons:($VS|length), sd_ve:($VS|map(.ve) as $v | ($v|add/length) as $m | ($v|map((. - $m)|.*.)|add/length|sqrt)), mean_ve:($VS|map(.ve)|add/length), mean_tilt:($VS|map(.tilt)|add/length), sd_tilt:($VS|map(.tilt) as $v | ($v|add/length) as $m | ($v|map((. - $m)|.*.)|add/length|sqrt))}' mlb_games.jsonl
```

### F3 MLB walk-forward → `mlb_res_walkforward.json`
`fE` is the prior-season visiting-fielder errors per game at the venue, shrunk with K=81 toward the league and centred. `fH` is the same for both teams' hits per game. `base` = home offence + away offence + home pitching allowed + away pitching allowed − 2·league, all from prior-season per-game hits.
```
jq -s -c 'unique_by(.pk) as $G | ($G | group_by(.y) | map(. as $S | {y:.[0].y, lgE:($S|map(.ae)|add/length), lgH:($S|map(.hh + .ah)|add/length/2), V:(group_by(.v) | reduce .[] as $g ({}; .[($g[0].v|tostring)] = {n:($g|length), ve:($g|map(.ae)|add), hits:($g|map(.hh + .ah)|add)})), O:(reduce $S[] as $g ({}; .[($g.h|tostring)] += [$g.hh] | .[($g.a|tostring)] += [$g.ah]) | with_entries(.value |= (add/length))), P:(reduce $S[] as $g ({}; .[($g.h|tostring)] += [$g.ah] | .[($g.a|tostring)] += [$g.hh]) | with_entries(.value |= (add/length)))}) | reduce .[] as $x ({}; .[($x.y|tostring)] = $x)) as $ST | [$G[] | select(.y >= 2024) | . as $g | $ST[((.y - 1)|tostring)] as $p | $p.V[(.v|tostring)] as $pv | select($pv != null and $pv.n >= 30 and $p.O[(.h|tostring)] != null and $p.O[(.a|tostring)] != null) | {y, v, ve:.ae, hits:(.hh + .ah), fE:(($pv.ve + 81*$p.lgE)/($pv.n + 81) - $p.lgE), fH:(($pv.hits + 81*2*$p.lgH)/($pv.n + 81) - 2*$p.lgH), base:($p.O[(.h|tostring)] + $p.O[(.a|tostring)] + $p.P[(.h|tostring)] + $p.P[(.a|tostring)] - 2*$p.lgH)}] as $R | def ols(x; y): (map(x)|add/length) as $mx | (map(y)|add/length) as $my | (map((x - $mx)*(y - $my))|add) as $sxy | (map((x - $mx)|.*.)|add) as $sxx | ($sxy/$sxx) as $b | (map((y - $my - $b*(x - $mx))|.*.)|add) as $sse | (map((y - $my)|.*.)|add) as $sst | (group_by(.v) | map((map((x - $mx)*(y - $my - $b*(x - $mx)))|add)|.*.)|add) as $meat | {b:$b, se_venue:(($meat|sqrt)/$sxx), r2:(1 - $sse/$sst), n:length}; {n:($R|length), venues:($R|map(.v)|unique|length), sd_fE:($R|map(.fE) as $v | ($v|add/length) as $m | ($v|map((. - $m)|.*.)|add/length|sqrt)), visitor_err_on_fE:($R|ols(.fE; .ve)), hits_resid_on_fH:($R|ols(.fH; (.hits - .base))), hits_on_base:($R|ols(.base; .hits)), by_year:($R|group_by(.y)|map({y:.[0].y, ve:ols(.fE; .ve), hr:ols(.fH; (.hits - .base))}))}' mlb_games.jsonl
```

### F4 NFL team-game tackles → `nfl_tg.jsonl`
The 2020 and 2026 headers were checked: they share the column positions used here (0-based: 8 season_type, 9 game_id, 10 team, 11 opponent, 64 solo, 65 with_assist, 66 assists). The `gsub` replaces each quoted field with `Q`, so no columns shift.
```
grep -h "" /workspace/master-betting/data/raw/nfl_week_2020.csv … nfl_week_2025.csv /workspace/master-betting/data/_guardian_backfill/2026-12-26/nfl/nfl_week_2026.csv | jq -R -n -c '[inputs | gsub("\"[^\"]*\"";"Q") | split(",") | select(.[0] != "player_id" and .[8] == "REG") | {g:.[9], t:.[10], o:.[11], so:(.[64]|tonumber? // 0), as:(.[66]|tonumber? // 0), wa:(.[65]|tonumber? // 0)}] | group_by([.g, .t]) | .[] | {g:.[0].g, t:.[0].t, o:.[0].o, so:(map(.so)|add), as:(map(.as)|add), wa:(map(.wa)|add), np:length}' > nfl_tg.jsonl
```

### F5 NFL games slim → `nfl_games_slim.jsonl`
```
grep -h -E "^20(19|2[0-6])_" /workspace/master-betting/data/raw/nfl_games.csv | jq -R -c 'gsub("\"[^\"]*\"";"Q") | split(",") | select(.[2] == "REG") | {src:"gm", g:.[0], gd:.[4], at:.[7], ht:.[9], loc:.[11], roof:.[33], sid:.[44]}' > nfl_games_slim.jsonl
```

### F6 NFL join → `nfl_game_tk.jsonl`
```
cat nfl_games_slim.jsonl nfl_tg.jsonl ../CLA-509_scripts/nfl_def.jsonl | jq -n -c 'reduce inputs as $r ({G:{}, T:{}, P:{}}; if $r.src == "gm" then .G[$r.g] = $r elif $r.src == "tm" then .P[$r.k] = $r.pl elif $r.src == "def" then . else .T[$r.g + "|" + $r.t] = $r end) | . as $S | $S.G | to_entries[] | .value as $g | select($g.g >= "2020" and $g.gd < "2026-12-27") | ($g.g | split("_")) as $p | ($p[0]|tonumber) as $s | ($p[1]|tonumber) as $w | $S.T[$g.g + "|" + $g.ht] as $H | $S.T[$g.g + "|" + $g.at] as $A | $S.P[([$s, $w, $g.ht]|tojson)] as $hp | $S.P[([$s, $w, $g.at]|tojson)] as $ap | select($H != null and $A != null and $hp != null and $ap != null) | {g:$g.g, s:$s, w:$w, gd:$g.gd, ht:$g.ht, at:$g.at, loc:$g.loc, sid:$g.sid, roof:$g.roof, htk:($H.so + $H.as), atk:($A.so + $A.as), has:$H.as, aas:$A.as, hso:$H.so, aso:$A.so, hpl:$hp, apl:$ap}' > nfl_game_tk.jsonl
```
In this file `htk` is the home defence's combined tackles, so it divides by `apl` (the visiting offence's plays). `atk` divides by `hpl`.

### F7 NFL persistence → `nfl_res_persistence.json`
```
jq -s -c 'def corr(f; g): …as F2…; def sd(f): (map(f)|add/length) as $m | (map((f - $m)|.*.)|add/length|sqrt); map(select(.loc == "Home")) as $G | ($G | group_by(.s) | map({s:.[0].s, R:(reduce .[] as $g ({}; .[$g.at] += [[$g.atk, $g.hpl, $g.aas]]) | with_entries(.value |= {r:((map(.[0])|add)/(map(.[1])|add)), ash:((map(.[2])|add)/(map(.[0])|add))}))}) | reduce .[] as $x ({}; .[($x.s|tostring)] = $x.R)) as $ROAD | ($G | group_by([.s, .ht]) | map(. as $X | {s:.[0].s, ht:.[0].ht, n:length, tot:((map(.htk + .atk)|add)/(map(.hpl + .apl)|add)), vis:((map(.atk)|add)/(map(.hpl)|add)), hom:((map(.htk)|add)/(map(.apl)|add)), ash:((map(.has + .aas)|add)/(map(.htk + .atk)|add)), vash:((map(.aas)|add)/(map(.atk)|add)), hroad:$ROAD[(.[0].s|tostring)][.[0].ht]} | . + {tilt:(.hom - .vis), hom_minus_road:(.hom - .hroad.r), ash_minus_road:(.ash - .hroad.ash)})) as $VS | ($VS | reduce .[] as $r ({}; .[$r.ht + "_" + ($r.s|tostring)] = $r)) as $L | {cells:($VS|length), sd_tot:($VS|sd(.tot)), mean_tot:($VS|map(.tot)|add/length), sd_vis:($VS|sd(.vis)), sd_ash:($VS|sd(.ash)), mean_ash:($VS|map(.ash)|add/length), sd_tilt:($VS|sd(.tilt)), mean_tilt:($VS|map(.tilt)|add/length), pers:([range(2020; 2026)] | map(. as $y | [$VS[] | select(.s == $y) | . as $a | $L[.ht + "_" + (($y+1)|tostring)] as $b | select($b != null) | {a:$a, b:$b}] as $P | {pair:"\($y)->\($y+1)", n:($P|length), tot:($P|corr(.a.tot; .b.tot)), vis:($P|corr(.a.vis; .b.vis)), tilt:($P|corr(.a.tilt; .b.tilt)), hom_minus_road:($P|corr(.a.hom_minus_road; .b.hom_minus_road)), ash:($P|corr(.a.ash; .b.ash)), vis_ash:($P|corr(.a.vash; .b.vash)), ash_minus_road:($P|corr(.a.ash_minus_road; .b.ash_minus_road))}))} | . + {mean_pers:(.pers | {tot:(map(.tot)|add/length), vis:(map(.vis)|add/length), tilt:(map(.tilt)|add/length), hom_minus_road:(map(.hom_minus_road)|add/length), ash:(map(.ash)|add/length), vis_ash:(map(.vis_ash)|add/length), ash_minus_road:(map(.ash_minus_road)|add/length)})}' nfl_game_tk.jsonl
```

### F8 NFL walk-forward → `nfl_res_walkforward.json`
Shrinkage uses K = 8 games' worth of plays (65 visiting plays per game, 30 visiting tackles per game for the assisted share, 130 plays for the total), applied to prior-season home-stadium sums.
```
jq -s -c 'map(select(.loc == "Home")) as $G | ($G | group_by(.s) | map(. as $S | {s:.[0].s, lgv:((map(.atk + .htk)|add)/(map(.hpl + .apl)|add)), lga:((map(.aas + .has)|add)/(map(.atk + .htk)|add)), V:(group_by(.ht) | reduce .[] as $x ({}; .[$x[0].ht] = {n:($x|length), atk:($x|map(.atk)|add), hpl:($x|map(.hpl)|add), aas:($x|map(.aas)|add), tk:($x|map(.atk + .htk)|add), pl:($x|map(.hpl + .apl)|add), as:($x|map(.aas + .has)|add)}))}) | reduce .[] as $x ({}; .[($x.s|tostring)] = $x)) as $ST | [$G[] | select(.s >= 2021) | . as $g | $ST[((.s - 1)|tostring)] as $p | $p.V[.ht] as $v | select($v != null) | {s, ht, yv:(.atk/.hpl), ya:(.aas/.atk), yt:((.atk + .htk)/(.hpl + .apl)), fv:((($v.atk + 8*65*$p.lgv)/($v.hpl + 8*65)) - $p.lgv), fa:((($v.aas + 8*30*$p.lga)/($v.atk + 8*30)) - $p.lga), ft:((($v.tk + 8*130*$p.lgv)/($v.pl + 8*130)) - $p.lgv)}] as $R | def ols(x; y): …as F3 but clustered by .ht…; def sd(f): …; {n:($R|length), sd_fv:($R|sd(.fv)), sd_fa:($R|sd(.fa)), sd_ft:($R|sd(.ft)), vis_rate_on_fv:($R|ols(.fv; .yv)), vis_ash_on_fa:($R|ols(.fa; .ya)), tot_rate_on_ft:($R|ols(.ft; .yt)), late_2024_2026:($R|map(select(.s >= 2024))|{fv:ols(.fv; .yv), fa:ols(.fa; .ya), ft:ols(.ft; .yt)})}' nfl_game_tk.jsonl
```
The `ols` here is F3's `ols` with `group_by(.ht)` in place of `group_by(.v)`.

### F9 NFL within-game crew correlation → `nfl_res_crewcorr.json` and `_by_season.json`
The same home stat crew records both defences. If crews differ, the home and visiting assisted shares in the same game should correlate.
```
jq -s -c 'def corr…; map(select(.loc == "Home" and .htk > 0 and .atk > 0)) | {n:length, within_game_corr_ash:corr(.has/.htk; .aas/.atk), within_game_corr_rate:corr(.htk/.apl; .atk/.hpl), by_era:(group_by(.s >= 2024)|map({late:(.[0].s >= 2024), n:length, ash:corr(.has/.htk; .aas/.atk), rate:corr(.htk/.apl; .atk/.hpl)}))}' nfl_game_tk.jsonl
jq -s -c 'def corr…; map(select(.loc == "Home" and .htk > 0 and .atk > 0) | {s, ha:(.has/.htk), aa:(.aas/.atk), hr:(.htk/.apl), ar:(.atk/.hpl)}) | group_by(.s) | map((map(.ha + .aa)|add/length/2) as $ma | (map(.hr + .ar)|add/length/2) as $mr | {s:.[0].s, lg_ash:$ma, lg_rate:$mr, ash:corr(.ha; .aa), rate:corr(.hr; .ar), n:length})' nfl_game_tk.jsonl
```

### F10 NCAAF extract → `cfb_tk.jsonl`
```
cat /workspace/master-betting/data/raw/cfb/summary/*[0-9].json | jq -c 'select(.boxscore.players != null and (.boxscore.players|length) == 2) | (.header.competitions[0].date // "") as $d | select($d < "2026-12-27") | (.header.competitions[0].competitors | map({key:.id, value:.homeAway}) | from_entries) as $HA | (.boxscore.teams | map({key:.team.id, value:((.statistics | map({key:.name, value:.displayValue}) | from_entries) as $s | (($s.rushingAttempts|tonumber? // 0) + ($s.completionAttempts // "0-0" | split("-") | .[1] | tonumber? // 0)))}) | from_entries) as $PL | [.boxscore.players[] | .team.id as $t | (.statistics | map(select(.name == "defensive")) | .[0]) as $D | {t:$t, ha:$HA[$t], tot:([$D.athletes[]? | .stats[0] | tonumber? // 0]|add // 0), solo:([$D.athletes[]? | .stats[1] | tonumber? // 0]|add // 0), np:([$D.athletes[]?]|length), opl:null}] as $T | select(($T|length) == 2) | {gid:.header.id, d:$d[0:10], ns:(.header.competitions[0].neutralSite // false), v:(.gameInfo.venue.id // null), ty:(.header.season.type // null), teams:[$T[] | . as $x | . + {opl:([$PL | to_entries[] | select(.key != $x.t) | .value]|first)}]}' > cfb_tk.jsonl
```

### F11 NCAAF tilt → `cfb_res_tilt.json`
```
jq -s -c 'def corr…; def ms(f): (map(f)) as $v | ($v|add/length) as $m | {mean:$m, se:(($v|map((. - $m)|.*.)|add/(length - 1))/($v|length)|sqrt), n:($v|length)}; map(select((.ns|not) and (.teams|map(.opl > 20 and .tot > 0)|all))) | map((.teams|map(select(.ha == "home"))|first) as $h | (.teams|map(select(.ha == "away"))|first) as $a | select($h != null and $a != null) | {v, d, hr:($h.tot/$h.opl), ar:($a.tot/$a.opl), hash:(($h.tot - $h.solo)/$h.tot), aash:(($a.tot - $a.solo)/$a.tot)}) | {n:length, venues:(map(.v)|unique|length), tilt_rate:ms(.hr - .ar), tilt_ash:ms(.hash - .aash), mean_rate:(map(.hr + .ar)|add/length/2), mean_ash:(map(.hash + .aash)|add/length/2), within_game_corr_ash:corr(.hash; .aash), within_game_corr_rate:corr(.hr; .ar), half_split_possible:false}' cfb_tk.jsonl
```

### Leg-inventory greps (counts only)
- `grep -o -E "KXNFL[A-Z0-9]*-" data/prewarm_pool/latest_pool.json | sort | uniq -c` lists PASSYDSPROT, RECPROT, RECYDSPROT, RSHYDSPROT, SPREAD, TEAMTOTAL and TOTAL. There is no tackle series.
- The same grep over `data/real_kalshi_combos.jsonl` finds 19 NFL series and no tackle series. MLB appears only as `KXMLBGAME` (9 mentions). The pool files have no `KXMLB` ticker.
- `research/freebuff_runs/dabble_hedge_legs.csv` no longer exists. `data/dabble_board/*.json` has no market field matching `tackl`.
