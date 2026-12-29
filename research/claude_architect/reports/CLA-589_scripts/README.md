# CLA-589 scripts — follow-through on CLA-541 (official "zone composition")

Run 2026-12-28 ~04:17–04:35 PT, Claude Architect Worker 3. Inline `jq` only (`python3` needed approval in this runner and was not used).
No SQLite database opened. Every game row is dated before 2026-12-27 (v2 extract filters `d < "2026-12-27"`; slim ends 2026-10-20).

## Files

| File | Rows | Content |
|---|---|---|
| `pg_slim.jsonl` | 1,237 | 2025-26 NBA games from `data/nba_factors/summary_slim/*.json` play text: per team and per player FTA and points (points from make text: FT 1, "three point" 3, else 2) |
| `pg_v2.jsonl` | 344 | 2026-27 NBA final games from `data/raw/nba_v2/summary/*.json` box scores: per player MIN, PTS, FTA, home/away, starter |
| `sp_v2.jsonl` | 344 | 2026-27 NBA final scores + ESPN pickcenter spread (home line) and total |
| `pgz.jsonl` | 32,083 | Player-games joined to CLA-541 `nba_g541.jsonl` crew index with as-of centred `zc`, game realised composition `cg`, and the player's as-of season means `bf` (FTA) and `bp` (points) over strictly earlier games, `n0` = prior games |
| `chain_results.json` | — | Player-level chain output (T1) |
| `dir_results.json` | — | Directional home-FTA crew index output (T3) |

Extract validation: slim team FTA sums equal the CLA-148 box FTA in 1,222 of 1,227 games (1,226 within 2). Play-text points run 2.2 short per game (some and-one / tip text forms), so points from slim are a secondary outcome.

## Programs (exact bodies as run; working dir is the repo root; `S=research/claude_architect/reports`)

### E1 slim extract
```
cat data/nba_factors/summary_slim/*.json | jq -c '(.competitors | map({key: .id, value: .homeAway}) | from_entries) as $HA | [.plays[]? | select((.ath|length) > 0 and ((.x // "") | test(" makes | misses "))) | {a: .ath[0], tm: .tm, ft: ((.x|test("free throw")) ), mk: (.x|test(" makes ")), three: (.x|test("three point"))}] as $P | {gid: (.id|tostring), d: (.date[0:10]), src: "slim", teams: ($P | group_by(.tm) | map({tm: .[0].tm, ha: $HA[.[0].tm], fta: (map(select(.ft))|length), pts: (map(select(.mk) | if .ft then 1 elif .three then 3 else 2 end)|add // 0)})), pl: ($P | group_by(.a) | map({a: .[0].a, tm: .[0].tm, fta: (map(select(.ft))|length), pts: (map(select(.mk) | if .ft then 1 elif .three then 3 else 2 end)|add // 0)}))}' > S/CLA-589_scripts/pg_slim.jsonl
```

### E2 v2 box extract
```
cat data/raw/nba_v2/summary/*.json | jq -c '(.header.competitions[0]) as $C | ($C.competitors | map({key: (.id|tostring), value: .homeAway}) | from_entries) as $HA | select($C.status.type.name == "STATUS_FINAL") | {gid: (.header.id|tostring), d: ($C.date[0:10]), src: "v2", close_spread_home: null, pl: [.boxscore.players[]? | (.team.id|tostring) as $t | .statistics[0].athletes[]? | select(.didNotPlay != true and (.stats|length) > 4) | {a: .athlete.id, n: .athlete.displayName, tm: $t, ha: $HA[$t], st: .starter, min: (.stats[0]|tonumber? // 0), pts: (.stats[1]|tonumber? // 0), fta: ((.stats[4]|split("-")[1])|tonumber? // 0)}]} | select(.d < "2026-12-27")' > S/CLA-589_scripts/pg_v2.jsonl
```

### E3 spreads
```
cat data/raw/nba_v2/summary/*.json | jq -c '(.header.competitions[0]) as $C | select($C.status.type.name == "STATUS_FINAL" and $C.date[0:10] < "2026-12-27") | {gid: (.header.id|tostring), d: $C.date[0:10], hs: ($C.competitors[] | select(.homeAway == "home") | .score | tonumber), as: ($C.competitors[] | select(.homeAway == "away") | .score | tonumber), sp: ((.pickcenter // [])[0].spread // null), ou: ((.pickcenter // [])[0].overUnder // null)}' > S/CLA-589_scripts/sp_v2.jsonl
```

### B1 player-game builder (writes `pgz.jsonl`)
As-of centring identical to CLA-541 P5: for game g, mean/SD of `ic` over same-season rated games (`nmin > 29`) with an earlier date if ≥ 30, else prior season. Player state keyed `season:athlete`, emitted before update.
```
cat S/CLA-541_scripts/nba_g541.jsonl S/CLA-589_scripts/pg_slim.jsonl S/CLA-589_scripts/pg_v2.jsonl | jq -s -c '(map(select(has("refs") and (.s == 2025 or .s == 2026)))) as $G | ($G | sort_by(.d)) as $GS | ($G | map({key: .gid, value: .}) | from_entries) as $GM | ($GS | map(. as $g | ($GS | map(select(.s == $g.s and .d < $g.d and .nmin > 29)) ) as $cur | (if ($cur|length) >= 30 then $cur else ($GS|map(select(.s == ($g.s - 1) and .nmin > 29))) end) as $ref | (if ($ref|length) > 1 then (($ref|map(.ic)|add)/($ref|length)) as $m | (($ref|map((.ic - $m)*(.ic - $m))|add)/($ref|length)|sqrt) as $sd | {key: $g.gid, value: {zc: (($g.ic - $m)/$sd), nmin: $g.nmin, s: $g.s, cg: $g.c, ptsg: $g.p}} else empty end)) | from_entries) as $Z | [ .[] | select(has("pl")) | . as $r | ($r.teams // [] | map({key: .tm, value: .ha}) | from_entries) as $HA | $r.pl[] | {gid: $r.gid, d: $r.d, src: $r.src, a, tm, ha: (.ha // $HA[.tm]), st: (.st // null), min: (.min // null), fta, pts} ] | sort_by(.d) | reduce .[] as $x ({P: {}, out: []}; ($Z[$x.gid]) as $z | if $z == null then . else ((($z.s|tostring) + ":" + $x.a)) as $k | (.P[$k] // {n: 0, f: 0, p: 0}) as $st | .out += [($x + {zc: $z.zc, nmin: $z.nmin, s: $z.s, cg: $z.cg, n0: $st.n, bf: (if $st.n > 0 then $st.f/$st.n else null end), bp: (if $st.n > 0 then $st.p/$st.n else null end)})] | .P[$k] = {n: ($st.n + 1), f: ($st.f + $x.fta), p: ($st.p + $x.pts)} end) | .out[]' > S/CLA-589_scripts/pgz.jsonl
```

### T1 player chain (game-clustered OLS)
```
jq -s -c 'def ols($R): ($R|length) as $n | (($R|map(.x)|add)/$n) as $mx | (($R|map(.y)|add)/$n) as $my | ($R|map((.x - $mx)*(.x - $mx))|add) as $sxx | ($R|map((.y - $my)*(.y - $my))|add) as $syy | (($R|map((.x - $mx)*(.y - $my))|add)/$sxx) as $b | ($R|group_by(.gid)|map(map((.x - $mx)*((.y - $my) - $b*(.x - $mx)))|add|. * .)|add) as $meat | ((($meat|sqrt)/$sxx)) as $se | {n: $n, g: ($R|map(.gid)|unique|length), b: ($b*1000|round/1000), se: ($se*1000|round/1000), z: (($b/$se)*100|round/100), r: (($b*(($sxx/$syy)|sqrt))*1000|round/1000), sdy: ((($syy/$n)|sqrt)*100|round/100)}; map(select(((.s == 2025 and .src == "slim") or (.s == 2026 and .src == "v2")) and .nmin > 29 and .n0 >= 5 and .bf != null)) as $A | [ ["star_bf6", ($A|map(select(.bf >= 6)))], ["mid_bf3to6", ($A|map(select(.bf >= 3 and .bf < 6)))], ["low_bf_lt3", ($A|map(select(.bf < 3)))] ] | map(.[0] as $k | .[1] as $R | {k: $k, mean_bf: (($R|map(.bf)|add/length)*100|round/100), fta_on_zc: ols($R|map({gid, x: .zc, y: (.fta - .bf)})), pts_on_zc: ols($R|map({gid, x: .zc, y: (.pts - .bp)})), fta_on_realised_c: ols($R|map(select(.cg != null))|map({gid, x: .cg, y: (.fta - .bf)})), s2025_fta: ols($R|map(select(.s == 2025))|map({gid, x: .zc, y: (.fta - .bf)})), s2026_fta: ols($R|map(select(.s == 2026))|map({gid, x: .zc, y: (.fta - .bf)}))})' S/CLA-589_scripts/pgz.jsonl
```

### T2 NBA legs, game-clustered SE and tier calibration
Same `ols` with `group_by(.gid)`; input `S/CLA-541_scripts/legs541_nba.jsonl`; `x = sgn*zc`, `y = hit − mid`; classes by **mid** (CLA-541 used ask, so n differs). Tiers HI `zc ≥ 1`, LO `zc ≤ −1`.

### T3 directional crew index (home FTA − away FTA)
Official running sum of `dh − league mean dh` (league = all earlier 2025-26/2026-27 games, used once > 50), shrink K = 20, update after the whole day; rated `nmd > 29`; ATS = home margin + home spread.
```
cat S/CLA-541_scripts/nba_g541.jsonl S/CLA-589_scripts/pg_slim.jsonl S/CLA-589_scripts/pg_v2.jsonl S/CLA-589_scripts/sp_v2.jsonl | jq -s -c 'def corr($x; $y): ($x|length) as $n | (($x|add)/$n) as $mx | (($y|add)/$n) as $my | ([range(0;$n)] | map(($x[.] - $mx)*($y[.] - $my))|add) as $sxy | ($x|map((. - $mx)*(. - $mx))|add) as $sxx | ($y|map((. - $my)*(. - $my))|add) as $syy | ($sxy/(($sxx*$syy)|sqrt)) as $r | {r: ($r*1000|round/1000), z: ($r*($n|sqrt)*100|round/100), b: (($sxy/$sxx)*100|round/100), n: $n}; (map(select(has("sp") and has("hs"))) | map({key: .gid, value: .}) | from_entries) as $SP | (map(select(.src == "slim" and .d < "2026-10-01")) | map({key: .gid, value: ((.teams|map(select(.ha == "home"))|.[0].fta // null) as $h | (.teams|map(select(.ha == "away"))|.[0].fta // null) as $a | {dh: (if $h != null and $a != null then $h - $a else null end)})}) | from_entries) as $D1 | (map(select(.src == "v2")) | map({key: .gid, value: {dh: ((.pl|map(select(.ha == "home"))|map(.fta)|add // 0) - (.pl|map(select(.ha == "away"))|map(.fta)|add // 0))}}) | from_entries) as $D2 | [ .[] | select(has("refs") and (.s == 2025 or .s == 2026)) | . + {dh: (if .s == 2025 then $D1[.gid].dh else $D2[.gid].dh end)} | select(.dh != null) ] | sort_by(.d) | (reduce (group_by(.d)|.[]) as $day ({R: {}, L: {n: 0, s: 0}, out: []}; . as $st | ($day | map(. as $g | ($g.refs|map($st.R[.] // {n: 0, sd: 0})) as $rs | $g + {idh: (($rs|map(.sd/(.n+20))|add)/($rs|length)), nmd: ($rs|map(.n)|min), lgm: (if $st.L.n > 0 then $st.L.s/$st.L.n else 0 end)})) as $rows | .out += $rows | reduce $rows[] as $x (.; (.L.n > 50) as $ok | (if $ok then ($x.dh - $x.lgm) else null end) as $res | (if $res == null then . else reduce $x.refs[] as $r (.; .R[$r] = {n: ((.R[$r].n // 0) + 1), sd: ((.R[$r].sd // 0) + $res)}) end) | .L.n += 1 | .L.s += $x.dh))) | .out | map(select(.nmd > 29)) as $A | ($A|map(select(.s == 2026 and $SP[.gid].sp != null))|map(. + {ats: (($SP[.gid].hs - $SP[.gid].as) + $SP[.gid].sp), mg: ($SP[.gid].hs - $SP[.gid].as)})) as $B | {persist_pooled: corr($A|map(.idh); $A|map(.dh - .lgm)), ats_2026: corr($B|map(.idh); $B|map(.ats)), margin_2026: corr($B|map(.idh); $B|map(.mg)), realised_dh_ats_2026: corr($B|map(.dh); $B|map(.ats))}'
```
(Per-season persistence and SD lines were in the same call; see `dir_results.json`.) Note: the league `L` state accumulates across both seasons, and one day's league update is applied inside the day loop after that day's rows are emitted, so it is as-of.

### T4 NCAAB confound
(a) full-sample home-conference demeaning of `ic` and `c` (diagnostic only, uses full-sample means);
(b) home-team demeaning (teams with ≥ 3 rated games);
Inputs `S/CLA-541_scripts/ncaab_g541.jsonl` + `S/CLA-044_scripts/analysis_2027.jsonl` (conferences, `conf_game`) or `S/CLA-148_scripts/ncaab_g.jsonl` (team ids `h`, `a`).
Team state for (c): `reduce (group_by(.d)|.[]) as $day ({S: {}, out: []}; …)`, emitting `th`/`ta` = home/away team `{n, s}` before adding the day's `c` to both teams; filter `nmin > 4 and th.n >= 3 and ta.n >= 3`; `tp = th.s/(th.n + 5) + ta.s/(ta.n + 5)`; closed-form two-regressor OLS with homoskedastic SE.
(c) **leak-free**: two-regressor OLS `c ~ ic + tp`, `tp` = sum over both teams of the team's as-of composition `S_c/(n + 5)` over strictly earlier dates (each team ≥ 3 prior games); same regression with `y = pts − DK close`.

## Golden values
- Star (as-of FTA ≥ 6/game) FTA on crew zc: −0.085 ± 0.102 per SD (n 1,591 player-games, 956 games). Points −0.165 ± 0.208. Realised game c: +0.161 ± 0.015 FTA per unit (z 10.65).
- Mid-usage (3–6 FTA) +0.044 ± 0.046; low (< 3) −0.007 ± 0.015.
- NBA YES points 85c+ (mid class) leg slope +2.5 ± 1.9 game-clustered (n 213 legs, 71 games); CLA-541 date-clustered SE was 1.3.
- Directional crew home-FTA index: persistence r 0.014 (n 523); vs ATS r −0.003 (n 239).
- NCAAB: r(IC, c) 0.173 → 0.043 after home-conference demeaning; 0.198 → 0.052 after home-team demeaning (n 1,071); leak-free crew coefficient 1.58 → 0.94 (z 3.22) given team priors; vs DK close crew-given-teams +1.07 pts per index unit (z 1.33, n 1,082).
