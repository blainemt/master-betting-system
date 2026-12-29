# CLA-502 scripts — cross-sport transfer of opponent blitz rate / QB response

Every program below ran inline with `jq` from `/workspace/master-betting/research/claude_architect/reports` (Python was refused in this runner). Run each as a single line. A `.jq` file cannot be executed here, so the bodies are kept in this README.

## Files

| File | Rows | Built from | Content |
|---|---|---|---|
| `nba_tg502.jsonl` | 688 | `CLA-163_scripts/nba_poss.jsonl` + `nba_tg.jsonl` | NBA team-games: `bp`/`obp` possessions, `tov`/`otov` turnovers, `stl`/`ostl` (the `stl` field looks mislabelled: r 0.00 with opponent turnovers), score |
| `nba_tgf502.jsonl` | 688 | `nba_tg502.jsonl` | As-of `fdt` (forced TOV rate as defence), `own` (own TOV rate), `stlr`, `ng`; realised `y_otov_rate`, `y_tov_rate` |
| `nba_tgj502.jsonl` | 688 | `nba_tgf502.jsonl` | Adds opponent `ofdt`, `oown`, `ostlr`, `ong` |
| `nba_legs502.jsonl` | 10,685 | `nba_tgj502.jsonl` + `CLA-053_scripts/nba_panel_box.jsonl` | Kalshi NBA legs with `ofdt`, `own`, `pr` (slate percentile of `ofdt`), `mp` mid, `hit` |
| `nhl_fc_games.jsonl` | 600 | `research/nhl/cos050_cos051_2026-12-22/phys/pbp/*.json` | Hits, giveaways, takeaways by home/away (`eventOwnerTeamId`) |
| `nhl_tf502.jsonl` | 1,200 | `nhl_fc_games.jsonl` | As-of `FP`, `LOSS`, `H` (shrink 5 games) plus opponent versions, realised `yFP`, `yLOSS` |
| `nhl_rows502.jsonl` | 14,997 | `nhl_tf502.jsonl` + `CLA-157_scripts/pl157.jsonl` + `kl157.jsonl` | `src` = `pg` (player-games, production means) or `kal` (Kalshi points legs) |
| `cfb_raw502.jsonl` | 314 | `data/raw/cfb/summary/*[0-9].json` | Team defensive totals and the leading passer line. **Contains sealed Dec 27+ games: filter `d < "2026-12-27"` first** |
| `res_*.json` | — | — | Result outputs quoted in the report |

## Programs

### P1 NHL forecheck counts
```
cat /workspace/master-betting/research/nhl/cos050_cos051_2026-12-22/phys/pbp/*.json | jq -c '. as $g | $g.homeTeam.id as $hid | {id: $g.id, d: $g.gameDate, h: $g.homeTeam.abbrev, a: $g.awayTeam.abbrev, c: (reduce ($g.plays[] | select(.typeDescKey == "hit" or .typeDescKey == "giveaway" or .typeDescKey == "takeaway")) as $p ({}; .[$p.typeDescKey + (if $p.details.eventOwnerTeamId == $hid then "_h" else "_a" end)] += 1))}' > CLA-502_scripts/nhl_fc_games.jsonl
```

### P2 NBA team-game turnovers
```
cat CLA-163_scripts/nba_poss.jsonl CLA-163_scripts/nba_tg.jsonl | jq -c -n '(reduce inputs as $r ({B: {}, T: []}; if $r.box then .B[$r.id] = $r.box else .T += [$r] end)) as $S | ($S.T | group_by(.id) | map(select(length == 2)) | map(. as $p | [($p[0] + {tov: $S.B[$p[0].id][$p[0].tid].tov, otov: $S.B[$p[0].id][$p[1].tid].tov, obp: $p[1].bp, ostl: $p[1].stl}), ($p[1] + {tov: $S.B[$p[1].id][$p[1].tid].tov, otov: $S.B[$p[1].id][$p[0].tid].tov, obp: $p[0].bp, ostl: $p[0].stl})]) | add | sort_by(.ts)) | .[] | {id, ts, sd, t, opp, ha, bp, obp, tov, otov, stl, ostl, sc, osc}' > CLA-502_scripts/nba_tg502.jsonl
```

### P3 NBA as-of features
```
jq -s -c 'group_by(.t) | map(sort_by(.ts) | . as $g | [range(0; length) as $i | ($g[0:$i] | map(select(.sd < $g[$i].sd))) as $P | ($P | map(.otov) | add // 0) as $fo | ($P | map(.obp) | add // 0) as $op | ($P | map(.tov) | add // 0) as $to | ($P | map(.bp) | add // 0) as $tp | ($P | map(.stl) | add // 0) as $st | {id: $g[$i].id, sd: $g[$i].sd, t: $g[$i].t, opp: $g[$i].opp, ng: ($P|length), fdt: (($fo + 300 * 0.142) / ($op + 300)), own: (($to + 300 * 0.142) / ($tp + 300)), stlr: (($st + 300 * 0.085) / ($op + 300)), fraw: (if $op > 0 then $fo / $op else null end), y_otov_rate: ($g[$i].otov / $g[$i].obp), y_tov_rate: ($g[$i].tov / $g[$i].bp)}]) | add | .[]' CLA-502_scripts/nba_tg502.jsonl > CLA-502_scripts/nba_tgf502.jsonl
jq -s -c '(reduce .[] as $r ({}; .[$r.id + "|" + $r.t] = $r)) as $M | map(. + {ofdt: $M[.id + "|" + .opp].fdt, oown: $M[.id + "|" + .opp].own, ostlr: $M[.id + "|" + .opp].stlr, ong: $M[.id + "|" + .opp].ng}) | .[]' CLA-502_scripts/nba_tgf502.jsonl > CLA-502_scripts/nba_tgj502.jsonl
```
Validity (r values in report section 2.2): a `corr(f; g)` def over rows with `ng >= 8 and ong >= 8`, pairing `ofdt`/`own`/`ostlr` against `y_tov_rate`. Split-half: per team, the first half of games' Σotov/Σobp against the second half's.

### P4 NBA leg join (slate-relative percentile)
```
cat CLA-502_scripts/nba_tgj502.jsonl CLA-053_scripts/nba_panel_box.jsonl | jq -c -n '(reduce inputs as $r ({M: {}, L: []}; if $r.ticker then .L += [$r] else .M[$r.id + "|" + $r.t] = $r end)) as $S | ($S.M | to_entries | map(.value) | group_by(.sd) | map(sort_by(.ofdt) as $a | ($a | length) as $n | [range(0; $n) as $i | {key: ($a[$i].id + "|" + $a[$i].t), value: (if $n > 1 then $i / ($n - 1) else 0.5 end)}]) | add | from_entries) as $PR | $S.L[] | . as $l | $S.M[$l.gid + "|" + $l.team] as $m | select($m != null) | {dt, gid, team, opp: $m.opp, player, market, thr, side, mp, cp, ask, hit, ofdt: $m.ofdt, own: $m.own, ng: $m.ng, ong: $m.ong, pr: $PR[$l.gid + "|" + $l.team], mean, sd, z, tip, lg}' > CLA-502_scripts/nba_legs502.jsonl
```

### P5 NBA tercile residuals (game-clustered SE), legs 85%+
```
jq -s -c 'def tb: if .pr < 0.3334 then "LOW" elif .pr > 0.6666 then "HIGH" else "MID" end; def cl: group_by(.gid) | map({n: length, r: (map(.hit - .mp) | add)}) as $G | ($G | map(.n) | add) as $N | ($G | map(.r) | add / $N) as $m | {n: $N, g: ($G|length), res: ($m * 1000 | round / 10), se: ((($G | map((.r - .n * $m) * (.r - .n * $m)) | add) | sqrt) / $N * 1000 | round / 10)}; map(select(.mp >= 0.85 and .ng >= 8 and .ong >= 8)) | group_by([.side, .market]) | map({k: (.[0].side + " " + .[0].market), all: cl, hr: ((map(.hit)|add/length)*1000|round/10), mp: ((map(.mp)|add/length)*1000|round/10), t: (group_by(tb) | map({(.[0]|tb): cl}) | add)}) | .[]' CLA-502_scripts/nba_legs502.jsonl
```
Pooled contrasts use the same `cl`, parameterised as `cl(f; k)` with `f` the residual (or signed residual `u` = (hit − mp) × (+1 NO / −1 YES)) and `k` the cluster key (`.gid` or `.dt`). Interaction: the median of `own` over the 85%+ rows splits LOOSE and SECURE; HP means `pr > 0.6666`.

### P6 NBA walk-forward offset (train dt < 2026-12-14)
```
jq -s -c 'def lg($p): ($p / (1 - $p)) | log; def sg($x): 1 / (1 + ($x * -1 | exp)); def cp($p): if $p < 0.005 then 0.005 elif $p > 0.995 then 0.995 else $p end; def adj($b): sg(lg(cp(.mp)) + $b * (.pr - 0.5) * (if .side == "no" then 1 else -1 end)); def ll($b): map(adj($b) as $q | if .hit == 1 then ($q | log) else (1 - $q | log) end) | add / length * -1; def br($b): map(adj($b) as $q | (.hit - $q) * (.hit - $q)) | add / length; map(select(.ng >= 8 and .ong >= 8 and .mp >= 0.85)) | (map(select(.dt < "2026-12-14"))) as $TR | (map(select(.dt >= "2026-12-14"))) as $TE | ([range(-20; 21)] | map(. / 10) | map(. as $b | {b: $b, l: ($TR | ll($b))}) | min_by(.l)) as $best | {ntr: ($TR|length), nte: ($TE|length), best_b: $best.b, tr_ll0: ($TR | ll(0)), tr_llb: $best.l, te_ll0: ($TE | ll(0)), te_llb: ($TE | ll($best.b)), te_br0: ($TE | br(0)), te_brb: ($TE | br($best.b))}' CLA-502_scripts/nba_legs502.jsonl
```
(The saved `res_nba_wf.json` also has rounding and calibration buckets.)

### P7 NHL as-of team features
```
jq -c '. as $g | ($g.c) as $c | ({id: $g.id, d: $g.d, T: $g.h, O: $g.a, hm: 1, hf: ($c.hit_h // 0), ha: ($c.hit_a // 0), tkf: ($c.takeaway_h // 0), gvo: ($c.giveaway_h // 0), gvf: ($c.giveaway_a // 0), otk: ($c.takeaway_a // 0)}), ({id: $g.id, d: $g.d, T: $g.a, O: $g.h, hm: 0, hf: ($c.hit_a // 0), ha: ($c.hit_h // 0), tkf: ($c.takeaway_a // 0), gvo: ($c.giveaway_a // 0), gvf: ($c.giveaway_h // 0), otk: ($c.takeaway_h // 0)})' CLA-502_scripts/nhl_fc_games.jsonl | jq -s -c '(map(.hf) | add / length) as $LH | (map(.tkf + .gvf) | add / length) as $LP | (map(.gvo + .otk) | add / length) as $LL | group_by(.T) | map(sort_by(.d) | . as $g | [range(0; length) as $i | ($g[0:$i] | map(select(.d < $g[$i].d))) as $P | ($P | length) as $n | {id: $g[$i].id, d: $g[$i].d, T: $g[$i].T, O: $g[$i].O, hm: $g[$i].hm, ng: $n, H: ((($P | map(.hf) | add // 0) + 5 * $LH) / ($n + 5)), FP: ((($P | map(.tkf + .gvf) | add // 0) + 5 * $LP) / ($n + 5)), LOSS: ((($P | map(.gvo + .otk) | add // 0) + 5 * $LL) / ($n + 5)), yFP: ($g[$i].tkf + $g[$i].gvf), yLOSS: ($g[$i].gvo + $g[$i].otk)}]) | add | (reduce .[] as $r ({}; .[($r.id|tostring) + "|" + $r.T] = $r)) as $M | map(. + {oH: $M[(.id|tostring) + "|" + .O].H, oFP: $M[(.id|tostring) + "|" + .O].FP, oLOSS: $M[(.id|tostring) + "|" + .O].LOSS, ong: $M[(.id|tostring) + "|" + .O].ng}) | .[]' > CLA-502_scripts/nhl_tf502.jsonl
```
Note: the league means `$LH/$LP/$LL` are full-period means used only as the shrinkage target (no outcome enters a feature); a strict version would use expanding league means.

### P8 NHL joins
```
cat CLA-502_scripts/nhl_tf502.jsonl CLA-157_scripts/pl157.jsonl CLA-157_scripts/kl157.jsonl | jq -c -n '(reduce inputs as $r ({M: {}, P: [], K: []}; if $r.FP then .M[($r.T) + "|" + $r.d] = $r elif $r.k then .K += [$r] else .P += [$r] end)) as $S | ($S.P[] | . as $p | $S.M[$p.T + "|" + $p.d] as $m | select($m != null) | {src: "pg", d, id, p, pos, T, O, s, pts, sm, pm, oFP: $m.oFP, oH: $m.oH, LOSS: $m.LOSS, ng: $m.ng, ong: $m.ong}), ($S.K[] | . as $k | $S.M[$k.tm + "|" + $k.d] as $m | select($m != null) | {src: "kal", d, id: $m.id, k, pl, pos, T: .tm, O: .opp, side: .sd, th, ask, bid, mid: ((.ask + .bid) / 2), cp, w, oFP: $m.oFP, oH: $m.oH, LOSS: $m.LOSS, ng: $m.ng, ong: $m.ong})' > CLA-502_scripts/nhl_rows502.jsonl
```
Tercile tests: cuts are the 1/3 and 2/3 quantiles of `oFP` over `pg` rows with `d < "2026-12-01"`, `ng >= 10`, `ong >= 10`. Residuals are `s − sm` and `pts − pm` (player-games), or `w − mid` (Kalshi), clustered by game id. Walk-forward: as in P6 with `adj($b) = sg(lg(cp(.mid)) + $b * ((.oFP - 20.1) / 1.04))`, NO legs 85%+, train `d < "2026-12-12"`.

### P9 NCAAB (CLA-061 feat.jsonl)
Filter `F.g >= 5 and D.g >= 5`, non-null `sp`, `ou`, `pace`, `nhat`. Cuts are the train-period (day < 2026-12-01) tercile quantiles of `D.dtor`, `F.dtor`, `F.tor`, `D.tor`. Outcomes: `mres`, cover, `mres >= 10`, `mres <= -10`, `tres`, |tres| ≥ 15, `pace - nhat`. Clustered by `day`. Full body as run: see the `res_ncaab.json` call in the session (same `cl(f)` def as P5, keyed by `.day`).

### P10 NCAAF
```
cat /workspace/master-betting/data/raw/cfb/summary/*[0-9].json | jq -c '. as $s | ($s.boxscore.players // []) as $P | select(($P | length) == 2) | ($P | map({t: .team.abbreviation, dfn: ((.statistics[] | select(.name == "defensive") | .totals) // null), qb: ((.statistics[] | select(.name == "passing") | .athletes | map({n: .athlete.displayName, s: .stats}) | .[0]) // null)})) as $T | {id: $s.header.id, d: $s.header.competitions[0].date, a: $T[0].t, b: $T[1].t, ta: $T[0], tb: $T[1]}' > CLA-502_scripts/cfb_raw502.jsonl
```
Analysis: keep `d < "2026-12-27"` (holdout), pressure = defensive `SACKS` (index 2) + `QB HUR` (index 5); the opponent's mean over at least 2 prior games, against the QB's own prior mean passing yards (at least 2 prior games with the same passer name).
