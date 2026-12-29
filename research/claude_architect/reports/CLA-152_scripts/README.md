# CLA-152 helper files (PP1 time-on-ice share)

Every number in the CLA-152 report came from single-line `jq` programs pasted inline on 2026-12-26/27. `python3`, DuckDB and `jq -f` are refused in the research runner. No SQLite database was opened and no parquet file was read. Run from the repo root. `S` stands for `research/claude_architect/reports/CLA-152_scripts` and must be typed in full where shell variables are refused.

`cla152_pp1_share_shadow.py` is a prototype of report section 7. **It has not been executed.** First test: `python3 cla152_pp1_share_shadow.py --selftest` must print `selftest ok`.

## Files

| File | Rows | What it is |
|---|---:|---|
| `espn_games_grading.jsonl` | 317 games | One row per ESPN NHL summary in `data/raw/grading/espn_nhl_*.json` (2026-10-28 to 2026-12-26 PT). `gid` ESPN event id, `ts` start (epoch), `d` Pacific date, `teams` (side, abbreviation, score), `P` 36 skaters: `id`, `nm`, `pos`, `t`, `toi`, `pp`, `sh` (seconds), `g`, `a`, `s` (shots on goal) |
| `feat.jsonl` | 11,412 | One row per skater-game with features from **earlier games only**. `sh10`, `sh3`, `shl`, `sha` = PP share over the player's last 10 / last 3 / last 1 / all earlier dressed games with this team; `rk5` rank by summed PP seconds over the team's last 5 games; `na` earlier dressed games; `nt` earlier team games; `tpp10` team PP seconds per game (last 10); `otppa10` opponent PP seconds conceded per game (last 10); `pt10`, `g10`, `s10`, `toi10` own per-game means; `stale`, `pstale` days since the team's / player's last game in the extract; `y` = this game's outcome (`pp`, `tpp`, `toi`, `g`, `a`, `s`) |
| `post.jsonl` | 11,412 | State **after** each skater-game (same fields, plus `nk` = initial + surname in capitals). Used for as-of joins to legs on dates with no ESPN file: take the latest row with `ts` before the leg's start |
| `legs_trk.jsonl` | 1,879 | Tracked Kalshi NHL points legs (`CLA-090_scripts/legs_fl.jsonl`, Dec 3-21) with `f` = latest `post` row before the scheduled start; 1,860 joined |
| `legs_plc.jsonl` | 1,516 | Placed Kalshi NHL points / goals / assists legs (`CLA-057_scripts/dataset_a_dedup.jsonl`) with `f` = latest `post` row dated before the leg date; 1,164 joined |
| `prodj.jsonl` | 10,708 | `CLA-068_scripts/joined.jsonl` (production v3 shots and points pmfs, outcomes) joined to `feat.jsonl` on date + letters-only name |
| `ladder.jsonl` | 81,456 | `CLA-083_scripts/nhl_legs.jsonl` (own-rate closed-form ladder rungs) joined to `feat.jsonl` on date + initial-surname key, rows with `na >= 5` |
| `dabble.jsonl` | 445 | `CLA-089_scripts/dabble_nhl_states.jsonl` joined to `feat.jsonl` on ESPN event id + name; 398 joined |
| `res_*.json` | | Result objects quoted in the report (one per pass, listed below) |

## Build programs

Extract (report 2.1):

```
cat data/raw/grading/espn_nhl_*.json | jq -c 'def sec: (split(":") | (.[0]|tonumber)*60 + (.[1]|tonumber)); (.header.competitions[0]) as $c | {gid: .header.id, ts: ($c.date[0:16] + ":00Z" | fromdateiso8601), teams: [$c.competitors[] | {ha: .homeAway, ab: .team.abbreviation, sc: (.score|tonumber)}], P: [.boxscore.players[] | .team.abbreviation as $t | .statistics[] | select(.name != "goalies") | .keys as $k | .athletes[] | select(.stats != null and (.stats|length) > 0) | ([$k, .stats] | transpose | map({(.[0]): .[1]}) | add) as $s | {id: .athlete.id, nm: .athlete.displayName, pos: .athlete.position.abbreviation, t: $t, toi: ($s.timeOnIce|sec), pp: ($s.powerPlayTimeOnIce|sec), sh: ($s.shortHandedTimeOnIce|sec), g: ($s.goals|tonumber), a: ($s.assists|tonumber), s: ($s.shotsTotal|tonumber)}]} | .d = (.ts - 28800 | strftime("%Y-%m-%d"))' > S/espn_games_grading.jsonl
```

Strictly-prior features (report 3). The state `H` is read before it is updated, so a row never sees its own game:

```
jq -s -c 'def mean: if length == 0 then null else (add / length) end; def shr: if length == 0 or ((map(.tpp)|add) < 1) then null else ((map(.pp)|add) / (map(.tpp)|add)) end; sort_by(.ts) | foreach .[] as $G ({H: {}, rows: []}; . as $S | ($G.P | group_by(.t) | map({t: .[0].t, tpp: ((map(.pp)|add)/5), pl: .})) as $T | ([range(0;2) as $i | $T[$i] as $tm | $T[1 - $i] as $op | ($S.H[$tm.t] // []) as $h | ($S.H[$op.t] // []) as $oh | ($h[-5:] | map(.pl[]) | group_by(.id) | map({id: .[0].id, v: (map(.pp)|add)}) | sort_by(0 - .v) | to_entries | map({key: .value.id, value: (.key + 1)}) | from_entries) as $rk5 | ($h[-10:] | map(.tpp) | mean) as $tpp10 | ($oh[-10:] | map(.tppa) | mean) as $otppa10 | $tm.pl[] | . as $p | ([$h[] | . as $g | ($g.pl[] | select(.id == $p.id)) as $r | {pp: $r.pp, tpp: $g.tpp, toi: $r.toi, g: $r.g, a: $r.a, s: $r.s, ts: $g.ts}]) as $ma | ($ma[-10:]) as $m10 | {gid: $G.gid, d: $G.d, ts: $G.ts, t: $tm.t, o: $op.t, hm: (if ($G.teams[] | select(.ab == $tm.t) | .ha) == "home" then 1 else 0 end), id: $p.id, nm: $p.nm, pos: $p.pos, y: {pp: $p.pp, tpp: $tm.tpp, toi: $p.toi, g: $p.g, a: $p.a, s: $p.s}, nt: ($h|length), na: ($ma|length), sh10: ($m10|shr), sh3: ($ma[-3:]|shr), shl: ($ma[-1:]|shr), sha: ($ma|shr), rk5: ($rk5[$p.id] // 99), tpp10: $tpp10, otppa10: $otppa10, pt10: ($m10|map(.g + .a)|mean), g10: ($m10|map(.g)|mean), s10: ($m10|map(.s)|mean), toi10: ($m10|map(.toi)|mean), pta: ($ma|map(.g + .a)|mean), ga: ($ma|map(.g)|mean), sa: ($ma|map(.s)|mean), stale: (if ($h|length) > 0 then (($G.ts - $h[-1].ts)/86400) else null end), pstale: (if ($ma|length) > 0 then (($G.ts - $ma[-1].ts)/86400) else null end)}]) as $rows | {H: (reduce range(0;2) as $i ($S.H; $T[$i] as $tm | $T[1 - $i] as $op | .[$tm.t] = ((.[$tm.t] // []) + [{ts: $G.ts, tpp: $tm.tpp, tppa: $op.tpp, pl: ($tm.pl | map({id, pp, toi, g, a, s}))}]))), rows: $rows}; .rows[])' S/espn_games_grading.jsonl > S/feat.jsonl
```

`post.jsonl` is the same program with the state updated first and the features computed from the new state (no `y`), plus `nk: (.nm | split(" ") | (.[0][0:1] + (.[1:] | join(""))) | ascii_upcase | gsub("[^A-Z]"; ""))`.

Leg joins. Kalshi player codes are `<team><initial><surname><number>` with a two- or three-letter team; the join strips digits and tries the three-letter split first, accepting it when a `post` row with that key and team exists:

```
grep -h -E '"nk":|"s":"nhl"' S/post.jsonl research/claude_architect/reports/CLA-090_scripts/legs_fl.jsonl | jq -n -c 'reduce inputs as $r ({P: {}, L: []}; if $r.nk != null then .P[$r.nk] += [$r] else .L += [$r] end) | .P as $P | .L[] | . as $l | ($l.tk | split("-")) as $s | ($s[2] | gsub("[0-9]"; "")) as $code | (if ($P[$code[3:]] // [] | any(.t == $code[0:3])) then [$code[3:], $code[0:3]] elif ($P[$code[2:]] // [] | any(.t == $code[0:2])) then [$code[2:], $code[0:2]] elif $P[$code[3:]] != null then [$code[3:], $code[0:3]] else [$code[2:], $code[0:2]] end) as $k | (($l.tip[0:19] + "Z" | fromdateiso8601) + 28800) as $tip | ([($P[$k[0]] // [])[] | select(.ts < $tip)]) as $c | (if ($c | map(select(.t == $k[1])) | length) > 0 then ($c | map(select(.t == $k[1]))) else $c end | max_by(.ts)) as $f | {tk: $l.tk, d: $l.tip[0:10], sd: $l.sd, th: $l.thr, a: $l.la, m: $l.lm, c: $l.c1, y: $l.hit, gid: $l.gid, tm: $k[1], nk: $k[0], f: (if $f == null then null else ($f | {sh10, sh3, shl, rk5, na, pt10, g10, a10, s10, toi10, tpp10, pos, age: (($tip - .ts)/86400)}) end)}' > S/legs_trk.jsonl
```

The placed-leg join is the same with `select(.d < $l.date)` and input `grep -h -E '"nk":|"sport":"nhl"' S/post.jsonl research/claude_architect/reports/CLA-057_scripts/dataset_a_dedup.jsonl`, keeping series `KXNHLPTS`, `KXNHLGOAL`, `KXNHLAST`. The other three joins use `cat S/feat.jsonl <other file> | jq -c -n '(reduce (limit(11412; inputs)) as $r ({}; .[<key>] = $r)) as $F | inputs | ...'`.

## Shared definitions for the analysis passes

```
def r4: (. * 10000 | round / 10000);
def lg: (. / (1 - .)) | log;  def sg: 1 / (1 + ((0 - .) | exp));
def clip: if . < 0.002 then 0.002 elif . > 0.998 then 0.998 else . end;
def cls: if .f.rk5 <= 5 and .f.sh10 >= 0.45 then "PP1" elif .f.sh10 >= 0.15 then "PP2" else "noPP" end;
def st(f): length as $n | (map(.y - f)|add/$n) as $r | (group_by(.d) | map(map(.y - f - $r)|add)) as $c | ($c|length) as $D | {n: $n, D: $D, hit: (map(.y)|add/$n|r4), p: (map(f)|add/$n|r4), gap: ($r|r4), se: (if $D > 1 then (((($D/($D-1)) * ($c|map(. * .)|add))|sqrt)/$n|r4) else null end), brier: (map((.y - f) | . * .)|add/$n|r4)};
def pd(f; g): length as $n | (map(((.y - f) | . * .) - ((.y - g) | . * .))|add/$n) as $m | (group_by(.d) | map(map(((.y - f) | . * .) - ((.y - g) | . * .) - $m)|add)) as $c | ($c|length) as $D | [($m * 100000 | round / 100000), (((($D/($D-1)) * ($c|map(. * .)|add))|sqrt)/$n * 100000 | round / 100000)];
def wf($K): (map(.d)|unique) as $dates | ($dates|length) as $nd | (reduce range(0; $nd) as $i ({}; .[$dates[$i]] = (($i * 5 / $nd) | floor))) as $B | (map(. + {b: $B[.d]})) as $R | [range(1;5) as $b | ($R | map(select(.b < $b))) as $tr | ($tr | group_by(.t) | map({key: .[0].t, value: {h: (map(.y)|add/length), p: (map(.p)|add/length)}}) | from_entries) as $T | ($tr | group_by(.t + "|" + .cl) | map({key: (.[0].t + "|" + .[0].cl), value: {n: length, sy: (map(.y)|add), sp: (map(.p)|add)}}) | from_entries) as $C | $R[] | select(.b == $b) | select($T[.t] != null) | $T[.t] as $t | ($C[.t + "|" + .cl] // {n: 0, sy: 0, sp: 0}) as $c | . + {pg: (((.p|clip|lg) + ($t.h|clip|lg) - ($t.p|clip|lg)) | sg), pc: (((.p|clip|lg) + ((($c.sy + $K * $t.h)/($c.n + $K))|clip|lg) - ((($c.sp + $K * $t.p)/($c.n + $K))|clip|lg)) | sg)}];
def fit: . as $R | (map(.x)|add/length) as $mx | ($R | map(. + {xc: (.x - $mx)})) as $Q | (reduce range(0;20) as $i ([0,0]; . as $w | ($Q | map(((.o + $w[0] + $w[1] * .xc) | sg) as $p | [($p - .y), (($p - .y) * .xc), ($p * (1 - $p)), ($p * (1 - $p) * .xc), ($p * (1 - $p) * .xc * .xc)])) as $s | ($s|map(.[0])|add) as $g0 | ($s|map(.[1])|add) as $g1 | ($s|map(.[2])|add) as $h00 | ($s|map(.[3])|add) as $h01 | ($s|map(.[4])|add) as $h11 | ($h00 * $h11 - $h01 * $h01) as $det | [($w[0] - ($h11 * $g0 - $h01 * $g1)/$det), ($w[1] - ($h00 * $g1 - $h01 * $g0)/$det)])) as $w | ($Q | map(((.o + $w[0] + $w[1] * .xc) | sg) as $p | . + {e: ($p - .y), v: ($p * (1 - $p))})) as $E | ($E|map(.v)|add) as $h00 | ($E|map(.v * .xc)|add) as $h01 | ($E|map(.v * .xc * .xc)|add) as $h11 | ($h00 * $h11 - $h01 * $h01) as $det | ($E | group_by(.d) | map([(map(.e)|add), (map(.e * .xc)|add)])) as $sc | ($sc|length) as $D | {n: ($R|length), D: $D, xsd: (($Q|map(.xc * .xc)|add/length)|sqrt|r4), a: ($w[0]|r4), b: ($w[1]|r4), se_b: ((($D/($D-1)) * ($sc | map(((0 - $h01) * .[0] + $h00 * .[1]) / $det | . * .) | add)) | sqrt | r4)};
```

- `st(f)`: hit rate, mean probability, gap and Brier with a date-clustered standard error.
- `pd(f; g)`: paired Brier difference `f - g` with a date-clustered standard error (negative favours `f`).
- `wf($K)`: five chronological date blocks; for test blocks 2-5 two shifts are learned on all earlier blocks and applied in log-odds: `pg` (one shift per leg type) and `pc` (one shift per leg type x PP class, shrunk to the leg-type values with `$K` pseudo-legs). The ladder pass uses the four date blocks already in `nhl_legs.jsonl` instead.
- `fit`: two-parameter logistic `logit P(hit) = offset + a + b * (x - mean x)` by Newton steps, date-clustered sandwich error for `b`. Rows need `o` (offset = logit of the baseline probability), `x`, `y`, `d`.

## Passes and result files

| Result file | Input | Selection | Report |
|---|---|---|---|
| (printed) | `feat.jsonl` | `na >= 5`, team PP seconds in the game `>= 120`; correlations and rank tables | 4 |
| `res_ladder.json` | `ladder.jsonl` | YES legs `p0 >= 0.90`; NO legs `0.015 < p0 <= 0.10` with `p = 1 - p0`, `y = 1 - y`; `st` by stat x side x class and rung x class; `wfb(200)` on blocks 2-4 | 5.2 |
| `res_fit_ladder.json` | `ladder.jsonl` | same legs, `o = logit(p)`, `x = sh10` (and `x = ppsh` for the proxy) | 5.1 |
| `res_prod.json` | `prodj.jsonl` | legs built from the production pmfs (`pts_no2`, `pts_no3`, `pts_yes1`, `sog_yes1`, `sog_yes2`, `sog_no3/4/5`), `p >= 0.90`; `st` by leg x class; `wf(200)` | 5.3 |
| `res_fit_prod.json` | `prodj.jsonl` | `fit` with `x = sh10`; foresight rows use `x = realized share` and `x = realized - sh10` | 5.1, 5.7 |
| `res_change.json` | `prodj.jsonl` | `x = shl - sh10`, `x = sh3 - sh10`; star-floor bands; halves split at 2026-11-23 | 5.6, 5.7 |
| `res_trk.json` | `legs_trk.jsonl` | `na >= 5`; `st` against ask, mid and `cal_p` by leg x class; `wf(100)` with `p = mid` | 5.4 |
| `res_fit_real.json`, `res_fit_delta_real.json` | `legs_trk.jsonl`, `legs_plc.jsonl`, `feat.jsonl` | NO legs, `o = logit(mid)` or `logit(ask)`, `x = sh10`, `x = shl - sh10`, `x = realized - sh10` | 5.1, 5.4, 5.7 |
| `res_plc.json` | `legs_plc.jsonl` | `st` against ask by series x side x rung x class | 5.5 |
| `res_game.json` | `espn_games_grading.jsonl` + `feat.jsonl` | games where both teams have 5+ earlier games; terciles of expected PP seconds and of top-unit concentration | 5.8 |
| `res_dabble.json` | `dabble.jsonl` | `na >= 5`; cells by stat, side, line, class | 5.9 |
| `res_pairs.json` | `feat.jsonl` | same-team pairs by class pair; phi of 2+ points, 1+ point, 1+ goal | 5.10 |

## Traps met in this run

- `data/raw/nhl_box/*.json` (NHL API) has no power-play ice time; only the ESPN summaries do (`powerPlayTimeOnIce`). ESPN `shotsTotal` is shots on goal (matches the production outcome on 10,692 of 10,708 rows).
- The ESPN folder holds 317 of roughly 600 games in its window and has no files for Dec 13-16 and Dec 19-25 (PT). Features for legs on those dates are older (299 of 1,780 tracked NO legs had a feature more than 4 days old).
- The `team` field in `legs_fl.jsonl` is not always the prefix used in the ticker (`LA` vs a three-letter code); stripping it with `ltrimstr` lost 259 legs on the first try.
- Two name keys collide across players (`AJOHANSSON`, `ALEE`); the join prefers the row whose team matches.
- `res_pairs.json` computes phi with one pooled marginal per pair type. That is right for same-class pairs and biased for mixed-class pairs (the two players have different base rates); for mixed pairs compare `p11` with the product of the two class marginals instead.
- The star-floor slope in `res_fit_prod.json` uses 414 rows; the band table in `res_change.json` uses 410 because that pass also requires a last-game share.
- A whole-window share would include the game being scored. All features here are built before the game; the "foresight" rows in section 5.7 use the realised share on purpose and are labelled as an upper bound.
