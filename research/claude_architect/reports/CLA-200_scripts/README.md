# CLA-200 scripts: programs and golden values

Written 2026-12-27. Report: `../cla-200_walk_forward_validation_2_top_actionable_discoveries_across.md`.

Python and DuckDB are refused in the parallel runner, so every number came from the single-line `jq` programs below, run from the repo root. Paths are relative to `research/claude_architect/reports/` unless they start with `data/`. Programs must stay on one line, with no apostrophes and no `#`.

## Files here

| File | Rows | Contents |
|---|---|---|
| `nba_sb_games.jsonl` | 549 | NBA scoreboard events Oct–Dec 2026: `cid` (ESPN event id), `cd` (UTC date), `note` (ESPN headline, e.g. "NBA Cup - Group Play"), `stype` (1 preseason, 2 regular) |
| `nba_dvp.jsonl` | 5,158 | NBA player-games (5+ earlier games, played) with as-of opponent-allowed sums: `G` position × unit cell, `P` position cell, `A` whole team. Each holds `ap/ep`, `ar/er`, `aa/ea` (actual and expected points, rebounds, assists) and `k` (player-games). Expected = the player's own mean of earlier games (`mp`, `mr`, `ma` from `CLA-058_scripts/pg2.jsonl`, verified strictly prior) |

Index used in the report: `(a/e − 1) × k/(k + K)` with K = 30 (`G`), 40 (`P`), 80 (`A`).

## P0 Build the two extracts

```
cat data/raw/nba_v2/scoreboard/2026-1[012]-*.json | jq -c '.events[]? | {cid: .id, cd: .date[0:10], note: ([.competitions[0].notes[]?.headline] | join("|")), stype: .season.type}' | jq -s -c 'unique_by(.cid) | .[]' > CLA-200_scripts/nba_sb_games.jsonl

jq -s -c '(group_by(.g) | reduce .[] as $grp ({}; .[$grp[0].g] = ($grp | map(.t) | unique))) as $gt | map(select(.min > 0 and .n20 >= 5 and .mp != null and .mp > 0) | . + {opp: (($gt[.g] - [.t])[0]), grp: (.pos + (if .st then "S" else "B" end)), pg: ("P" + .pos)}) | map(select(.opp != null)) | group_by(.sd) | reduce .[] as $day ({s: {}, out: []}; .s as $s | .out += ($day | map({g, sd, t, opp, nm, pos, st, grp, min, b10, pts, reb, ast, mp, mr, ma, n20, G: ($s[.opp][.grp] // null), P: ($s[.opp][.pg] // null), A: ($s[.opp]["ALL"] // null)})) | reduce $day[] as $r (.; reduce ($r.grp, $r.pg, "ALL") as $key (.; .s[$r.opp][$key] |= {ap: ((.ap // 0) + $r.pts), ep: ((.ep // 0) + $r.mp), ar: ((.ar // 0) + $r.reb), er: ((.er // 0) + $r.mr), aa: ((.aa // 0) + $r.ast), ea: ((.ea // 0) + $r.ma), k: ((.k // 0) + 1)}))) | .out[]' CLA-058_scripts/pg2.jsonl > CLA-200_scripts/nba_dvp.jsonl
```

Trap: without `select(.opp != null)` the build stops with "Cannot index object with null" (some games have rows for one team only after the filter).

## P1 Crew chief over four seasons (report 4.1)

```
cat CLA-148_scripts/nba_hist.jsonl CLA-148_scripts/nba_2026.jsonl | jq -s -c 'def mean: add/length; def corr(a; b): (map(a)|mean) as $ma | (map(b)|mean) as $mb | ((map((a - $ma)*(b - $mb))|add) / (((map((a - $ma)*(a - $ma))|add) * (map((b - $mb)*(b - $mb))|add)) | sqrt)); (map(select(.refs != null and (.refs|length) > 0 and .pts != null)) | unique_by(.gid)) as $G | ($G | group_by(.s) | reduce .[] as $x ({}; .[($x[0].s|tostring)] = ($x|map(.pts)|mean))) as $L | ($G | map({s, t: .h, pts}, {s, t: .a, pts}) | group_by((.s|tostring) + "|" + .t) | reduce .[] as $x ({}; .[($x[0].s|tostring) + "|" + $x[0].t] = ($x|map(.pts)|mean))) as $T | ($G | map(. + {r: (.pts - ($T[(.s|tostring) + "|" + .h] + $T[(.s|tostring) + "|" + .a] - $L[(.s|tostring)])), chief: .refs[0]}) | sort_by(.d)) as $R | ($R | map(.r) | (mean) as $m | (map((. - $m)*(. - $m))|mean|sqrt)) as $sd | ($R | group_by(.chief + "|" + (.s|tostring)) | map({chief: .[0].chief, s: .[0].s, n: length, mu: (map(.r)|mean), odd: ([to_entries[] | select(.key % 2 == 1) | .value.r] | if length > 0 then mean else 0 end), even: ([to_entries[] | select(.key % 2 == 0) | .value.r] | mean)}) | map(select(.n >= 12))) as $C | ($C | reduce .[] as $c ({}; .[$c.chief + "|" + ($c.s|tostring)] = $c)) as $M | [ $C[] | . as $c | $M[$c.chief + "|" + (($c.s + 1)|tostring)] as $nx | select($nx != null) | {s: $c.s, a: $c.mu, b: $nx.mu} ] as $P | ($R | reduce .[] as $g ({st: {}, out: []}; (.st[$g.chief] // {n: 0, s: 0}) as $c | .out += [{d: $g.d, s: $g.s, r: $g.r, n: $c.n, idx: ($c.s/($c.n + 30))}] | .st[$g.chief] = {n: ($c.n + 1), s: ($c.s + $g.r)}) | .out | map(select(.n >= 20))) as $W | {games: ($R|length), resid_sd: $sd, chief_seasons_ge12: ($C|length), obs_sd_of_means: ($C | map(.mu) | (mean) as $m | (map((. - $m)*(. - $m))|mean|sqrt)), null_sd_of_means: ($C | map($sd*$sd/.n) | mean | sqrt), max_min: [($C|map(.mu)|max), ($C|map(.mu)|min)], split_half_r: ($C | corr(.odd; .even)), yoy_pairs: ($P|length), yoy_r: ($P | corr(.a; .b)), yoy_by_season: ($P | group_by(.s) | map({s: .[0].s, n: length, r: corr(.a; .b)})), asof: ($W | {n: length, corr: corr(.idx; .r), terciles: (sort_by(.idx) | . as $w | (length) as $n | [$w[0:($n/3|floor)], $w[($n/3|floor):(2*$n/3|floor)], $w[(2*$n/3|floor):]] | map({n: length, idx: (map(.idx)|mean), mean_r: (map(.r)|mean), p_over_plus20: ((map(select(.r >= 20))|length)/length), p_under_minus20: ((map(select(.r <= (0 - 20)))|length)/length)}))})}'
```

Golden: games 4,004; residual SD 17.94; 111 chief-seasons; observed SD 3.49 against noise 3.58; max/min +10.32 / −9.52; split-half r 0.060; year-over-year r −0.245 on 70 pairs (−0.21, −0.21, −0.35); as-of n 3,060, corr −0.022; P(residual ≥ +20) by third 0.125 / 0.120 / 0.137.

## P2 NBA Cup (report 4.2)

```
cat CLA-200_scripts/nba_sb_games.jsonl CLA-058_scripts/pg2.jsonl | jq -s -c 'def cs(f): . as $r | ($r|length) as $n | if $n == 0 then {n:0} else (($r|map(f)|add)/$n) as $mu | ($r | group_by(.g) | map((map(f)|add) - (length*$mu))) as $s | ($s|length) as $D | {n:$n, games:$D, dates: ($r|map(.sd)|unique|length), mean: ($mu*100|round/100), se_game: (if $D>1 then (((($D/($D-1)) * ($s|map(.*.)|add)) | sqrt)/$n*100|round/100) else null end)} end; (map(select(.cid != null)) | reduce .[] as $r ({}; .[$r.cid] = $r.note)) as $SB | map(select(.cid == null and .min > 0 and .n >= 5 and .gap == 0 and (.newteam|not)) | . + {cat: (($SB[.g] // "") | if test("Group") then "cup_group" elif test("NBA Cup") then "cup_knockout" else "regular" end), blow: ((.mar | if . < 0 then (0 - .) else . end) >= 15)}) | {starters_blowout15_minutes: (map(select(.st and .blow)) | group_by(.cat) | map({cat: .[0].cat} + cs(.min - .b10))), starters_all_minutes: (map(select(.st)) | group_by(.cat) | map({cat: .[0].cat} + cs(.min - .b10))), starters_all_pts_minus_mean: (map(select(.st and .n20 >= 5)) | group_by(.cat) | map({cat: .[0].cat} + cs(.pts - .mp)))}'
```

Golden: blowout minutes vs baseline, Cup group −1.76 (SE 0.89, 83 rows, 11 games), regular −1.04 (0.36, 644 rows, 70 games); all games +1.00 / +2.52 (knockout) / +1.35; points vs own mean +0.67 / +0.35 / +0.73.

Leg check: `cat CLA-200_scripts/nba_sb_games.jsonl CLA-053_scripts/nba_panel_box.jsonl | jq -s` with the same `$SB` lookup on `.gid`, tight quotes `(.ask - .bid) < 0.05`, clustered by `.gid`. Golden: Cup 90c+ 275 legs, 91.6% against 93.5%; other games 3,507 legs, 92.8% against 93.4%.

## P3 Positional defence, player level (report 4.3)

```
jq -s -c 'def d($s; $K; a; e): if $s == null then 0 else ((($s|a) - ($s|e))/($s|e)) * ($s.k/($s.k + $K)) end; def reg(fx; fy): . as $r | ($r|length) as $n | (($r|map(fx)|add)/$n) as $mx | (($r|map(fy)|add)/$n) as $my | ($r|map((fx - $mx)*(fx - $mx))|add) as $sxx | (($r|map((fx - $mx)*(fy - $my))|add)/$sxx) as $b | ($r | group_by(.sd) | map(map((fx - $mx)*((fy - $my) - $b*(fx - $mx)))|add) | map(.*.)|add|sqrt) as $num | {n: $n, b: ($b*1000|round/1000), se: ($num/$sxx*1000|round/1000), sdx: ((($sxx/$n)|sqrt)*1000|round/1000)}; map(select(.G != null and .G.k >= 10 and .A != null and .A.k >= 40) | {sd, yp: (.pts - .mp), gp: (d(.G;30;.ap;.ep)*.mp), pp: (d(.P;40;.ap;.ep)*.mp), tp: (d(.A;80;.ap;.ep)*.mp)}) | {n: length, team: reg(.tp; .yp), pos: reg(.pp; .yp), pos_unit: reg(.gp; .yp), pos_unit_minus_team: reg(.gp - .tp; .yp)}' CLA-200_scripts/nba_dvp.jsonl
```

Golden (points): n 3,206; team 0.192 (0.237); position −0.056 (0.258); position × unit −0.201 (0.221); beyond team −0.451 (0.226). Swap `ap/ep/mp/pts` for the rebound and assist fields to get the other rows. The walk-forward MSE rows fit the slope on `sd < "2026-12-01"` and apply it after.

Leg join key: `gid + "|" + (player | ascii_downcase | gsub("[^a-z]"; ""))` against `g + "|" + nm` normalised the same way; the index is signed +1 for YES and −1 for NO. Golden at ask 0.90+: 2,115 legs, 88 games, slope +0.258 points per 10% (SE 0.933); thirds −1.8 / −0.4 / −0.6.

## P4 Favourite and longshot table (report 4.4)

```
jq -s -c 'def cs(f; k): . as $r | ($r|length) as $n | (($r|map(f)|add)/$n) as $mu | ($r | group_by(k) | map((map(f)|add) - (length*$mu))) as $s | ($s|length) as $D | {pp: ($mu*1000|round/10), se: (if $D>1 then (((($D/($D-1)) * ($s|map(.*.)|add)) | sqrt)/$n*1000|round/10) else null end)}; def row: {n: length, hit: ((map(.y)|add)/length*1000|round/10), ask: ((map(.a)|add)/length*1000|round/10), bid: ((map(.b)|add)/length*1000|round/10), taker_fav: cs(.y - .a; .d), maker_fav_at_bid: cs(.y - .b; .d), vs_mid: cs(.y - .m; .d), roi_taker_fav_pct: (((map(.y - .a - (0.07 * .a * (1 - .a)))|add) / (map(.a)|add))*1000|round/10), roi_maker_fav_pct: (((map(.y - .b)|add) / (map(.b)|add))*1000|round/10), roi_taker_longshot_pct: (((map(.b - .y - (0.07 * .b * (1 - .b)))|add) / (map(1 - .b)|add))*1000|round/10)}; map(select(.w < 5 and .a >= 0.90)) | row' CLA-188_scripts/dv_rows.jsonl
```

Golden: 10,869 legs; hit 93.4; ask 94.2; bid 92.1; hit − ask −0.8 (0.2); hit − bid +1.3 (0.2); hit − mid +0.2 (0.2); returns −1.3% / +1.4% / −22.4%. Per-leg fair ratio Σy/Σa = 0.99141.

## P5 Selection audit (report 4.5)

```
jq -s -c 'def band: if .a < 0.85 then "80" elif .a < 0.90 then "85" elif .a < 0.95 then "90" else "95" end; map(select(.w < 5) | {d, k: (.se + ":" + .sd + ":" + band), r: (.y - .a)}) as $rows | ($rows | map(.d) | unique) as $dates | [ $dates[7:][] as $t | ($rows | map(select(.d < $t)) | group_by(.k) | map({k: .[0].k, n: length, mu: ((map(.r)|add)/length)}) | map(select(.n >= 100)) | sort_by(.mu)) as $st | ($st[-3:] | map(.k)) as $top | ($st[:3] | map(.k)) as $bot | ($rows | map(select(.d == $t))) as $today | {top_prior: (($st[-3:] | map(.mu)|add)/3), bot_prior: (($st[:3] | map(.mu)|add)/3), top: ($today | map(select(.k as $k | $top | index($k))) | {n: length, s: (map(.r)|add // 0)}), bot: ($today | map(select(.k as $k | $bot | index($k))) | {n: length, s: (map(.r)|add // 0)}), all: ($today | {n: length, s: (map(.r)|add // 0)})} ] | . as $f | def pool(g): ($f | map(g.n) | add) as $n | ($f | map(g.s) | add) as $s | ($s/$n) as $mu | ($f | map(g.s - (g.n * $mu))) as $e | ($f|length) as $D | {n: $n, pp: ($mu*1000|round/10), se: (((($D/($D-1)) * ($e|map(.*.)|add)) | sqrt)/$n*1000|round/10)}; {folds: ($f|length), top_prior_pp: (($f|map(.top_prior)|add)/($f|length)*1000|round/10), bot_prior_pp: (($f|map(.bot_prior)|add)/($f|length)*1000|round/10), top_fwd: pool(.top), bot_fwd: pool(.bot), all_fwd: pool(.all)}' CLA-188_scripts/dv_rows.jsonl
```

Golden: 15 folds (Dec 10–26); best three +4.4 before, −0.8 (SE 1.9) after on 669 legs; worst three −5.5 before, +0.9 (0.8) after on 788; all legs −0.8 (0.2) on 14,299. With five cells and a 200-leg minimum: +1.9 → −1.8 (0.7) on 1,757 and −3.1 → −0.3 (0.7) on 1,802.

## P6 Forward checks (report 4.6)

S3 cell on `dv_rows.jsonl`: `.sp=="nba" and .w < 5 and .a >= 0.90 and .a < 0.96 and .sd=="yes" and (.se=="KXNBAPTS" or .se=="KXNBAAST")`. Golden: Dec 3–25 403 legs in 109 games, 89.1% against 92.2% (SE 1.1 by date, 1.8 by game); Dec 26 28 legs in 8 games, 92.9% against 92.4%.

Market baseline: `map(select(.w < 5 and .c >= 0.90))`, grouped by sport and period, Brier for `.c`, `.m` and `[.c, .m] | min`. Golden: NCAAB Dec 17–25 1,607 legs, hit 92.7, model 95.1, mid 93.3, Brier 0.06725 / 0.06544 / 0.06559.

## Notes for reuse

- `dv_rows.jsonl` has no `*PROT` flag and starts at an 80c ask; `w` is the quote width in cents.
- `pg2.jsonl` holds 272 of the season's games, so a player's rows are not his full game log; `mp`, `mr`, `ma` are still means of every earlier game he played.
- The first listed official in `refs` is treated as the crew chief.
- The Python prototype in the report's section 6.3 was not executed.
