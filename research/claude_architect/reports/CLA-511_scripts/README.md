# CLA-511 scripts (cross-sport transfer: potential assists and assist-to-pass %)

Report: `research/claude_architect/reports/cla-511_cross_sport_transfer_potential_assists_and_assist_to_pass.md`.

Every number in the report marked [M] came from an inline one-line `jq` program below. `python3` needed approval in this runner and was not used. No SQLite database, `-wal`/`-shm` file or parquet file was opened, and `data/` was not scanned. Inputs are sibling extracts (CLA-068, CLA-340, CLA-081, CLA-061) plus NHL play-by-play in `research/nhl/cos050_cos051_2026-12-22/phys/pbp/*.json`. No outcome dated on or after 2026-12-27 was used: the NHL pbp ends 2026-12-22, the NHL legs end 2026-12-26, the NFL rows are filtered to `s < 2026 or w < 17`, and the NCAAB rows to `day < "2026-12-27"`.

Paths below are relative to `/workspace/master-betting/research/claude_architect/reports`; the runs used absolute paths (a `cd` plus redirect is refused).

## Files

| File | Rows | What it is |
|---|---|---|
| `nhl_goals511.jsonl` | 600 games | Every non-shootout goal with scorer, primary assist (`a1`), secondary assist (`a2`), team side, situation code |
| `nhl_pg511.jsonl` | 21,600 skater-games | Box line plus `a1`, `a2` from pbp; team goals `tg`, team SOG `ts`. `a1 + a2` equals the box assists on all 21,600 rows |
| `nhl_asof511.jsonl` | skater-games with 5+ prior games | Strictly-prior (earlier date) last-20-game sums `G A1 A2 S TG TS`, plus same-game outcomes `y_*` |
| `nhl_prod511.jsonl` | 12,383 | `nhl_asof511` joined to the CLA-068 production v3 points pmf (`p1`, `p2`, `p3` = P(1+, 2+, 3+ points)); outcome agrees with the pbp on all rows |
| `nhl_legs511.jsonl` | 2,424 | CLA-340 Kalshi `KXNHLPTS` legs (Dec 3–26) joined to the as-of features; `exact` = joined to that game's strictly-prior row (2,123); the rest (Dec 22–26 games not in the pbp) use the player's latest window |
| `res_nhl_prod_terciles.jsonl` | 3 | Residual vs production pmf by tercile of luck z, A2 share, point share |
| `res_nhl_legs_terciles.jsonl` | 3 | Kalshi NO legs: hit vs `cp` by tercile, all / 85%+ / halves |
| `res_nhl_legs_contrasts.jsonl` | 3 | T3 − T1 on NO 85%+ legs, game-clustered |
| `res_nfl_volume_vs_conversion.json` | 1 | WR/TE targets vs yards-per-target persistence (CLA-081 `feat.jsonl`). The `hit_half_vol_x_league` field is a precedence bug (`length/length`) and always prints 100; ignore it |
| `res_ncaab_conv_luck_totals.json`, `res_ncaab_conv_luck_halves.json` | 1 each | NCAAB as-of three-point conversion luck vs the DraftKings close total |

## Feature definitions (as run)

- `luck` (NHL team conversion luck in the skater's games) = `(TG − 0.115·TS) / sqrt(0.115·TS)` over the last 20 prior games; 0.115 is the pooled team goals ÷ team SOG on the joined rows.
- `a2f` = `A2 / (G + A1 + A2)` (null when no points).
- `ipp` (point-share proxy, not on-ice IPP: no shift data) = `(G + A1 + A2) / TG`.
- Tercile cuts were fixed on production rows dated before 2026-12-01: luck −0.436 / 0.357; a2f 0.167 / 0.353; ipp 0.093 / 0.179. The Kalshi-leg passes reuse those cuts.
- NCAAB `luck3` = sum over both teams of (as-of offensive 3P% − league) + (as-of 3P% allowed − league), from CLA-061 `F`/`D`/`L` fields (already shrunk to league at low game counts).

## Programs

P1 goals (pbp → `nhl_goals511.jsonl`):
```
cat research/nhl/cos050_cos051_2026-12-22/phys/pbp/*.json | jq -c '. as $G | ($G.homeTeam.id) as $hid | {gid:$G.id, d:$G.gameDate, gt:$G.gameType, st:$G.startTimeUTC, h:$G.homeTeam.abbrev, a:$G.awayTeam.abbrev, gl:[$G.plays[] | select(.typeDescKey=="goal" and .periodDescriptor.periodType != "SO") | {t:(if .details.eventOwnerTeamId == $hid then "h" else "a" end), sc:.details.scoringPlayerId, a1:.details.assist1PlayerId, a2:.details.assist2PlayerId, sit:.situationCode, pt:.periodDescriptor.periodType}]}' > CLA-511_scripts/nhl_goals511.jsonl
```

P2 skater-games:
```
cat CLA-511_scripts/nhl_goals511.jsonl CLA-068_scripts/games.jsonl | jq -c -n '[inputs] as $all | ($all | map(select(has("gl"))) | reduce .[] as $g ({}; .[($g.gid|tostring)] = $g)) as $GL | $all[] | select(has("P")) | . as $G | ($GL[($G.id|tostring)]) as $gg | select($gg != null) | ($gg.gl) as $gl | ($G.P | map(select(.t=="h")) | map(.s) | add) as $hs | ($G.P | map(select(.t=="a")) | map(.s) | add) as $as | $G.P[] | select(.pos != "G") | . as $p | {gid:$G.id, d:$G.d, tm:(if $p.t=="h" then $G.h else $G.a end), op:(if $p.t=="h" then $G.a else $G.h end), p:$p.p, n:$p.n, pos:$p.pos, s:$p.s, g:([$gl[]|select(.sc==$p.p)]|length), a1:([$gl[]|select(.a1==$p.p)]|length), a2:([$gl[]|select(.a2==$p.p)]|length), ag:$p.a, tg:([$gl[]|select(.t==$p.t)]|length), ts:(if $p.t=="h" then $hs else $as end), tg_ev:([$gl[]|select(.t==$p.t and .sit=="1551")]|length)}' > CLA-511_scripts/nhl_pg511.jsonl
```

P3 as-of last-20:
```
jq -s -c 'group_by(.p) | .[] | sort_by(.d) | . as $R | range(0; length) as $i | $R[$i] as $r | [$R[0:$i][] | select(.d < $r.d)] | .[-20:] as $W | ($W|length) as $n | select($n >= 5) | {d:$r.d, gid:$r.gid, p:$r.p, n:$r.n, pos:$r.pos, tm:$r.tm, op:$r.op, n20:$n, G:($W|map(.g)|add), A1:($W|map(.a1)|add), A2:($W|map(.a2)|add), S:($W|map(.s)|add), TG:($W|map(.tg)|add), TS:($W|map(.ts)|add), y_pts:($r.g+$r.a1+$r.a2), y_a:($r.a1+$r.a2), y_a1:$r.a1, y_a2:$r.a2, y_g:$r.g, y_tg:$r.tg, y_ts:$r.ts}' CLA-511_scripts/nhl_pg511.jsonl > CLA-511_scripts/nhl_asof511.jsonl
```

P4 split-half reliability (odd/even games, players with 24+ games):
```
jq -s -c 'map(select(.d < "2026-12-27")) | group_by(.p) | map(select(length >= 24) | sort_by(.d) | {o:[to_entries[]|select(.key%2==0)|.value], e:[to_entries[]|select(.key%2==1)|.value]} | {a1o:((.o|map(.a1)|add)/(.o|length)), a1e:((.e|map(.a1)|add)/(.e|length)), a2o:((.o|map(.a2)|add)/(.o|length)), a2e:((.e|map(.a2)|add)/(.e|length)), go:((.o|map(.g)|add)/(.o|length)), ge:((.e|map(.g)|add)/(.e|length)), so:((.o|map(.s)|add)/(.o|length)), se:((.e|map(.s)|add)/(.e|length)), ipo:((.o|map(.a1+.a2+.g)|add)/((.o|map(.tg)|add)+0.001)), ipe:((.e|map(.a1+.a2+.g)|add)/((.e|map(.tg)|add)+0.001)), tso:((.o|map(.tg)|add)/(.o|map(.ts)|add)), tse:((.e|map(.tg)|add)/(.e|map(.ts)|add)), apo:((.o|map(.a1+.a2)|add)/((.o|map(.tg)|add)+0.001)), ape:((.e|map(.a1+.a2)|add)/((.e|map(.tg)|add)+0.001))}) as $X | def corr(a;b): ($X|length) as $n | ($X|map(a)|add/$n) as $ma | ($X|map(b)|add/$n) as $mb | ($X|map((a-$ma)*(b-$mb))|add) / ((($X|map((a-$ma)*(a-$ma))|add) * ($X|map((b-$mb)*(b-$mb))|add))|sqrt); {players:($X|length), r_A1:(corr(.a1o;.a1e)*1000|round/1000), r_A2:(corr(.a2o;.a2e)*1000|round/1000), r_G:(corr(.go;.ge)*1000|round/1000), r_SOG:(corr(.so;.se)*1000|round/1000), r_IPPproxy:(corr(.ipo;.ipe)*1000|round/1000), r_assist_share_of_team_goals:(corr(.apo;.ape)*1000|round/1000), r_teamSHpct_in_his_games:(corr(.tso;.tse)*1000|round/1000)}' CLA-511_scripts/nhl_pg511.jsonl
```
Golden: `{"players":529,"r_A1":0.559,"r_A2":0.478,"r_G":0.59,"r_SOG":0.815,"r_IPPproxy":0.773,"r_assist_share_of_team_goals":0.658,"r_teamSHpct_in_his_games":0.156}`

P5 production join, P6 production terciles, P7 Kalshi-leg join, P8 leg terciles, P9 offset fit, P10 contrasts, P11 NFL, P12–P13 NCAAB: the bodies are exactly the commands recorded in the session transcript and summarised in the report (§3–§6). Key goldens:

- P9 offset: `{"feature":"team_conv_luck_z_clip3","ntr":907,"nte":368,"b":0.1256,"brier_te_price":0.07848,"brier_te_offset":0.07897}`
- P10 contrasts (NO legs, cp ≥ 0.85, T3 − T1, game-clustered): luck −1.2 ± 2.4 (z −0.49); a2f +2.5 ± 2.1 (z 1.19); ipp −2.0 ± 3.7 (z −0.56).
- P11 NFL: `r_tgt8_to_next_tgt 0.527`, `r_ypt8_to_next_ypt 0.089`, `r(tgt8·ypt8, recy) 0.442`, `r(tgt8, recy) 0.421`, `r(m8, recy) 0.434`; recy ÷ (tgt8 · 7.92) by ypt tercile 0.866 / 0.957 / 1.083.
- P12 NCAAB: `r(luck3, total − close) 0.035`, n 1,234.

P9 offset fit body (Newton, one coefficient, train Dec 3–14, test Dec 15–26):
```
jq -s -c '. as $X | def nf(tr): reduce range(0;25) as $it (0; . as $b | (tr | map(((.cp|log) - ((1-.cp)|log)) as $o | (1/(1+((0-($o + $b*.z))|exp))) as $q | {g:((.w - $q)*.z), h:($q*(1-$q)*.z*.z)}) | {g:(map(.g)|add), h:(map(.h)|add)}) as $s | $b + ($s.g/($s.h+0.000001))); def br(rows; b): rows | map(((.cp|log) - ((1-.cp)|log)) as $o | (1/(1+((0-($o + b*.z))|exp))) as $q | (.w - $q)*(.w - $q)) | add/length; ($X|map(select(.sd=="no" and .cp>=0.85 and .cp<0.995) | . + {z:([[.luck,3]|min, -3]|max)})) as $Y | ($Y|map(select(.d < "2026-12-15"))) as $TR | ($Y|map(select(.d >= "2026-12-15"))) as $TE | nf($TR) as $b | {feature:"team_conv_luck_z_clip3", ntr:($TR|length), nte:($TE|length), b:($b*10000|round/10000), brier_te_price:(br($TE;0)*100000|round/100000), brier_te_offset:(br($TE;$b)*100000|round/100000)}' CLA-511_scripts/nhl_legs511.jsonl
```

## Traps met

- jq `(A)/(B) as $L | …` binds `as` to B only (known CLA-505 trap); parenthesise the whole quotient.
- `map(select(…))|length/length` prints 1 (precedence); write `(map(select(…))|length) / length`.
- CLA-081 `vol8`/`eff` mean carries / shrunk yards per carry for RBs and targets / shrunk yards per target for WR/TE. Mixing positions gives r(vol8, next targets) = −0.009, a Simpson artifact.
