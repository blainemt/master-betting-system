# CLA-094 helper files

Built 2026-12-26 PT with single-line inline `jq` (Python, DuckDB and awk are refused in the research runner). Read-only on `data/` and on other reports' extracts. No database, no network, no production file touched. `R/` below stands for `research/claude_architect/reports/`.

## Files

| File | Rows | Built from | Content |
|---|---:|---|---|
| `cla094_paid_feed_features.py` | | report §8 | Prototype extractor and shadow-row builder. **Not executed.** Run `--selftest` first; its golden values are the jq numbers in the report |
| `nhl_twin.jsonl` | 3,223 game rows + 32 team rows | `R/CLA-060_scripts/goalie_games.jsonl`, `R/CLA-084_scripts/feat.jsonl` | As-of twins of the two Evolving-Hockey numbers the booster builder uses (fields below) |
| `slate_2026-12-26.jsonl` | 11 | `research/nhl/near_tip/nhl_near_tip_2026-12-26.json` | Dec 26 NHL games with goalie names and statuses |

### `nhl_twin.jsonl` fields

Game rows (seasons 2024-25, 2025-26 and 2026-27 to Dec 22): `gid`, `s` season start year, `d`, `h`, `a`, `tot` final total, `nh`/`na` games each team had played this season before this one, `lm` running league mean of shots on goal per game (both teams), `evt` shot-event twin, `sh_h`/`sh_a` starter's games-played share, `rh`/`ra` role (`starter`, `backup`, `unknown`), `gq`, `sc10`, `scS` (copied from CLA-084), `shots` this game's shots on goal (outcome, not a feature).

- `evt` = sum over the two teams of `(S_T + 10·lm) / (n_T + 10)`, where `S_T` is the total shots on goal (both sides) in the team's earlier games this season and `n_T` the number of those games.
- `sh_x` = the starter's appearances this season before this game ÷ the largest such count on his team. Null when the team's largest count is under 5 or the starter is unknown. Role is `backup` below 0.5. This is the as-of version of `load_goalie_roles` in `research/live_snipe/tail_total_boosters.py`.

Team rows (`kind: "team"`, 2026-27 only): `team`, `n` games, `evpg` shots on goal per game both sides, `totpg` goals per game both sides. These use the whole season to date and are only for the fidelity check against the snapshot.

## Programs

### P1. Build `nhl_twin.jsonl` (one chronological pass; team state is updated after the row is written)

```
cat R/CLA-060_scripts/goalie_games.jsonl R/CLA-084_scripts/feat.jsonl | jq -s -c '(map(select(has("gs"))) | group_by([.gid,.t]) | map({k: ((.[0].gid|tostring)+":"+.[0].t), sa: (map(.sa)|add), st: ((map(select(.gs==1))|.[0].id) // null), ids: (map(select(.toi > 0))|map(.id))}) | reduce .[] as $r ({}; .[$r.k] = $r)) as $TG | map(select(has("tot") and .s >= 2024)) | sort_by([.d,.gid]) | reduce .[] as $g ({st: {}, lg: {n:0, sum:0}, out: [], miss: 0}; $TG[($g.gid|tostring)+":"+$g.h] as $h | $TG[($g.gid|tostring)+":"+$g.a] as $a | if $h == null or $a == null then .miss += 1 else (.st[$g.h] // {s:0}) as $H0 | (.st[$g.a] // {s:0}) as $A0 | (if $H0.s == $g.s then $H0 else {s:$g.s, n:0, ev:0, gs:0, gp:{}} end) as $H | (if $A0.s == $g.s then $A0 else {s:$g.s, n:0, ev:0, gs:0, gp:{}} end) as $A | ($h.sa + $a.sa) as $shots | (if .lg.n >= 100 then .lg.sum/.lg.n else 57 end) as $lm | def shr($T; $id): ([$T.gp[]] | max // 0) as $top | if $top < 5 or $id == null then null else (($T.gp[($id|tostring)] // 0) / $top) end; def role($x): if $x == null then "unknown" elif $x >= 0.5 then "starter" else "backup" end; shr($H; $h.st) as $sh | shr($A; $a.st) as $sa | .out += [{gid:$g.gid, s:$g.s, d:$g.d, h:$g.h, a:$g.a, tot:$g.tot, nh:$H.n, na:$A.n, lm:$lm, evt: ((($H.ev + 10*$lm)/($H.n+10)) + (($A.ev + 10*$lm)/($A.n+10))), sh_h: $sh, sh_a: $sa, rh: role($sh), ra: role($sa), gq:$g.gq, sc10:$g.sc10, scS:$g.scS, shots:$shots}] | .st[$g.h] = {s:$g.s, n:($H.n+1), ev:($H.ev+$shots), gs:($H.gs+$g.tot), gp: (reduce $h.ids[] as $i ($H.gp; .[($i|tostring)] = ((.[($i|tostring)] // 0) + 1)))} | .st[$g.a] = {s:$g.s, n:($A.n+1), ev:($A.ev+$shots), gs:($A.gs+$g.tot), gp: (reduce $a.ids[] as $i ($A.gp; .[($i|tostring)] = ((.[($i|tostring)] // 0) + 1)))} | .lg.n += 1 | .lg.sum += $shots end) | (.out[]), (.st | to_entries[] | select(.value.s == 2026) | {kind:"team", team: .key, n: .value.n, evpg: (.value.ev/.value.n), totpg: (.value.gs/.value.n)})' > R/CLA-094_scripts/nhl_twin.jsonl
```

### P2. The builder's team xG number and its pair distribution (report §3.2)

```
jq -R -s -c 'split("\n") | map(select(length>0)) | .[1:] | map(gsub("\"";"") | split(",")) | map({t: .[2], toi: (.[5]|tonumber), xgf: (.[11]|tonumber), xga: (.[12]|tonumber)}) | group_by(.t) | map((map(.toi)|add) as $T | {t: .[0].t, xgf: ((map(.toi*.xgf)|add)/$T), xga: ((map(.toi*.xga)|add)/$T)} | . + {ev: (.xgf + .xga)}) | sort_by(.ev) as $S | ($S|map(.ev)) as $E | [range(0;32) as $i | range($i+1;32) as $j | ($E[$i] + $E[$j])] as $P | {teams: $S, mean_ev: ($E|add/length), pairs: ($P|length), share_gt_005: (($P|map(select(. > 0.05))|length)/($P|length))}' data/_guardian_paid_feeds/evolving_hockey/2026-12-26/EH_rapm_sk_stats_ev_regular_2026-12-26.csv
```

### P3. Twin audit of the xG vetoes (report §4.3)

Tercile and 74th-percentile cut points come from seasons before the test season; rows need five earlier games for both teams. The top-5 rule ranks `evt` inside each date with more than five games.

```
jq -s -c 'def rate($k): {n: length, bust: (map(select(.tot >= $k))|length), hit: (if length > 0 then ((1 - (map(select(.tot >= $k))|length)/length)*10000|round/100) else null end)}; map(select(has("tot"))) as $all | ($all | map(select(.nh >= 5 and .na >= 5))) as $ok | [ (2025, 2026) as $T | ($ok | map(select(.s < $T)) | map(.evt) | sort) as $q | ($q|length) as $n | $q[($n/3|floor)] as $c1 | $q[(2*$n/3|floor)] as $c2 | $q[(0.74*$n|floor)] as $c74 | (($ok | map(select(.s < $T and .tot >= 10)) | length) / $n) as $b10 | ($ok | map(select(.s < $T))) as $tr | $ok[] | select(.s == $T) | (if .evt < $c1 then 0 elif .evt < $c2 then 1 else 2 end) as $b | ($tr | map(select((if .evt < $c1 then 0 elif .evt < $c2 then 1 else 2 end) == $b))) as $sb | . + {b: $b, veto74: (.evt >= $c74), p0: $b10, pb: ((($sb|map(select(.tot >= 10))|length) + 50*$b10)/(($sb|length) + 50)), y: (if .tot >= 10 then 1 else 0 end)} ] as $te | ($all | group_by(.d) | map(select(length > 5) | sort_by(0 - .evt) | to_entries | map(.value + {top5: (.key < 5)})) | flatten) as $sl | {test_n: ($te|length), ter_o95: ([0,1,2]|map(. as $b | $te|map(select(.b == $b))|rate(10))), veto74_o95: {veto: ($te|map(select(.veto74))|rate(10)), keep: ($te|map(select(.veto74|not))|rate(10))}, brier0: (($te|map((.p0 - .y)*(.p0 - .y))|add)/($te|length)), brierB: (($te|map((.pb - .y)*(.pb - .y))|add)/($te|length)), top5_o95: {veto: ($sl|map(select(.top5))|rate(10)), keep: ($sl|map(select(.top5|not))|rate(10))}}' R/CLA-094_scripts/nhl_twin.jsonl
```

### P4. Goalie-role bands (report §4.4)

```
jq -s -c 'def rate($k): {n: length, bust: (map(select(.tot >= $k))|length)}; map(select(has("tot") and .sh_h != null and .sh_a != null)) | map(. + {mx: ([.sh_h, .sh_a]|max), mn: ([.sh_h, .sh_a]|min)}) as $k | {known: ($k|length), max_share_bands_o95: ([[0,0.25],[0.25,0.5],[0.5,0.75],[0.75,1.01]] | map(. as $b | {lo: $b[0], r: ($k|map(select(.mx >= $b[0] and .mx < $b[1]))|rate(10))})), dual_by_season: ($k|map(select(.mx < 0.5))|group_by(.s)|map({s: .[0].s, r: rate(10)})), dual_mean_tot: ($k|map(select(.mx < 0.5))|map(.tot)|add/length), rest_mean_tot: ($k|map(select(.mx >= 0.5))|map(.tot)|add/length)}' R/CLA-094_scripts/nhl_twin.jsonl
```

### P5. NCAAB walk-forward tercile test (report §5.3)

Six weekly test blocks from Nov 15. For each block, feature and leg: tercile cut points and hit rates come from lined games before the block start; the tercile rate is shrunk toward the pooled training rate with 50 pseudo-games. A block is skipped when fewer than 150 training games have the feature. The Brier difference is clustered by date.

```
jq -s -c 'def legs: [{f:"no_over",k:25},{f:"no_over",k:30},{f:"yes_over",k:25},{f:"yes_over",k:30},{f:"no_fav",k:20},{f:"no_fav",k:25}]; def yy($L): if $L.f=="no_over" then (if .tres < $L.k then 1 else 0 end) elif $L.f=="yes_over" then (if .tres > (0 - $L.k) then 1 else 0 end) else (if .mres < $L.k then 1 else 0 end) end; def ft($n): if $n=="pace" then .nhat elif $n=="mis" then ((.tf - .td) | if . < 0 then (0 - .) else . end) elif $n=="emg" then (if .F.g >= 4 and .D.g >= 4 then (.F.em - .D.em) else null end) else (if .F.g >= 4 and .D.g >= 4 then ((.F.em - .D.em) * .nhat / 100 - .sp) else null end) end; map(select(.sp != null and .ou != null and .tres != null and .mres != null)) as $all | [ ("2026-11-15","2026-11-22","2026-11-29","2026-12-06","2026-12-13","2026-12-20") as $F | (($F + "T00:00:00Z" | fromdateiso8601) + 604800 | todate | .[0:10]) as $E | ("pace","mis","emg","mgap") as $n | ($all | map(select(.day < $F and (ft($n) != null)))) as $tr | ($tr | map(ft($n)) | sort) as $q | ($q|length) as $N | select($N >= 150) | $q[($N/3|floor)] as $c1 | $q[(2*$N/3|floor)] as $c2 | def bk: ft($n) as $v | if $v < $c1 then 0 elif $v < $c2 then 1 else 2 end; legs[] as $L | (($tr | map(yy($L)) | add) / $N) as $p0 | ([0,1,2] | map(. as $b | ($tr | map(select(bk == $b))) as $s | ((($s | map(yy($L)) | add) // 0) + 50 * $p0) / (($s|length) + 50))) as $pb | $all[] | select(.day >= $F and .day < $E and (ft($n) != null)) | {n: $n, L: ($L.f + (if $L.f == "yes_over" then "-" else "+" end) + ($L.k|tostring)), b: bk, y: yy($L), p0: $p0, pb: $pb[bk], day, F: $F} ] | group_by([.n, .L]) | map(. as $g | ($g|length) as $N | (($g | map((.pb - .y)*(.pb - .y) - (.p0 - .y)*(.p0 - .y)) | add) / $N) as $mu | {feat: $g[0].n, leg: $g[0].L, n: $N, ter: ([0,1,2] | map(. as $b | ($g|map(select(.b == $b))) as $s | {n: ($s|length), hit: (if ($s|length) > 0 then (($s|map(.y)|add)/($s|length)*10000|round/100) else null end)})), brier0: (($g|map((.p0 - .y)*(.p0 - .y))|add)/$N), diff: $mu, se: (($g | group_by(.day) | map((map((.pb - .y)*(.pb - .y) - (.p0 - .y)*(.p0 - .y)) | add) - $mu * length) | map(. * .) | add | sqrt) / $N)}) | .[]' R/CLA-061_scripts/feat.jsonl
```

The heavy-favourite version (report §5.4) is the same loop restricted to `.p >= 0.85`, with the outcome `.won`, the baseline `.p` (power-de-vigged closing probability) and a tercile shift `sum(won − p) / (n + 100)` from the training block; a block needs 60 training games.

### P6. KenPom coverage and raw-versus-adjusted correlations (report §2.3, §5.2)

```
cat R/CLA-051_scripts/kenpom_wide_2026-12-26.jsonl R/CLA-044_scripts/analysis_2027.jsonl | jq -s -c 'def corr(a; b): (map(a)|add/length) as $ma | (map(b)|add/length) as $mb | ((map((a - $ma)*(b - $mb))|add) / ((map((a - $ma)*(a - $ma))|add|sqrt) * (map((b - $mb)*(b - $mb))|add|sqrt))); (map(select(has("TeamName")))) as $K | ($K | reduce .[] as $k ({}; .[$k.espn_id] = $k)) as $KM | map(select(has("h_id"))) as $G | ($G|map(select(.lined))) as $L | {lined: ($L|length), lined_both: ($L|map(select($KM[.h_id] != null and $KM[.a_id] != null))|length), r_Tempo_AdjTempo: ($K|corr(.Tempo; .AdjTempo)), r_rawEM_AdjEM: ($K|corr((.OE - .DE); .AdjEM))}'
```

## Traps met

- A letters-only name key fails on `Daniil Tarasov (G)`; the vendor adds a parenthesised position to three names that collide with another player. Strip the parenthesis first. The production builder already does (`_norm_name`).
- The goalie export has no row for a goalie with one game. Eight goalies in our 2026-27 logs are absent for that reason.
- Cut points taken from earlier NHL seasons do not split the next season evenly: league shot volume fell each year, so 70% of test games landed in the low bin and a "74th percentile" cut flagged 5% of games. A fixed threshold on a level drifts; a within-slate rank does not.
- The first NCAAB run failed with a divide-by-null on a block that had no training rows for the efficiency features. The 150-game guard fixes it.
- `head` on `R/CLA-060_scripts/games.jsonl` prints very long rows; use `cut -c` or pick fields.
