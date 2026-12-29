# CLA-523 scripts: cross-sport transfer of PP1 time-on-ice share

Run from `/workspace/master-betting/research/claude_architect/reports/`. Every program is a single line of jq with no apostrophes, because the parallel runner allows that and denies `python3`. Every input is an extract that an earlier brief wrote. No database was opened, and no row is dated December 27, 2026 or later. The one exception is that `shadow_legs_all.jsonl` contains Dec 27 rows; they are dropped by `slate_date < "2026-12-27"` before anything is read.

## Files

| File | Rows | What |
|---|---|---|
| `pg523.jsonl` | 7,605 | NBA player-games (344 games, Oct 20 – Dec 25 PT) from `CLA-117_scripts/stints.jsonl`. Fields: `sd` Pacific slate date, `sec` on-floor seconds, `q4` fourth-quarter seconds, `gs` garbage seconds, `gsec` game garbage seconds, `gl` game length (s), `tq = 720 − gsec` (competitive Q4 seconds), `cs = (q4 − gs)/tq` (closing share, null if `tq < 120`), `os = sec/gl` (overall floor share) |
| `asof523.jsonl` | 5,086 | Each NBA player-game with strictly prior last-10 features: `cs10`, `os10`, `tilt = cs10 − os10`, `mn10`, `sr10`, `c3` (last-3 closing share). Requires 5+ prior games with a closing share |
| `legs523.jsonl` | 13,591 | `CLA-346_scripts/legs346.jsonl` NBA Kalshi legs (panel Dec 3–25; Protected Dec 21–25) plus `cs10`, `os10`, `tilt`, `mn10`, and tonight's realised `rcs`/`ros`, plus `mid` (= (ask+bid)/2, or ask when bid is null, which covers every Protected row). 13,174 have a tilt |
| `res_nba_fit523.jsonl` | 8 | Offset logistic fits (offset = logit mid) and walk-forward Brier |
| `res_nba_dabble523.json` | 6 | Dabble NBA legs by tilt tercile against Dabble fair `pf` |
| `nhl_sg523.jsonl` | 11,412 | NHL skater-games from `CLA-152_scripts/espn_games_grading.jsonl` (317 games, Oct 28 – Dec 26). `pks = sh / (team Σsh / 4)`, `pps = pp / (team Σpp / 5)`, capped at 1, null if the team total is under 30 s. `key` = Kalshi-style first initial + surname, capitals A–Z only |
| `nhl_legs523.jsonl` | 2,871 | `CLA-242_scripts/shadow_legs_all.jsonl` graded legs before Dec 27, joined on team + key + earlier date: `pk10`, `pp10` (last 10, 5+ needed), `toi10`, `pts10`, `s10`, `pos`. 2,793 have `pk10` |
| `res_nhl_pk_prod523.jsonl` | 4 | Production NHL pmf (`CLA-152_scripts/prodj.jsonl`) against realised results, split by PK/PP class |

## Programs (in run order)

1. `pg523.jsonl`
```
jq -c 'def ptd: (.d | strptime("%Y-%m-%dT%H:%MZ") | mktime - 28800 | strftime("%Y-%m-%d")); (.ngsec + .gsec) as $gl | (720 - .gsec) as $tq | {g, sd:ptd, id, n, t, opp, st, sec, q4, gs, gsec, gl:$gl, tq:$tq, cs:(if $tq >= 120 then ((.q4 - .gs) / $tq) else null end), os:(.sec / $gl), fm, tng}' CLA-117_scripts/stints.jsonl > CLA-523_scripts/pg523.jsonl
```
Garbage time in CLA-117 is fourth-quarter only and never ends, so `gs ⊆ q4`. This was checked: 0 rows have `q4 < gs`. Game lengths are 2,880, 3,180 and 3,480 s.

2. `asof523.jsonl`
```
jq -s -c 'def mean: if length == 0 then null else add / length end; group_by(.id) | map(sort_by(.sd) | . as $a | range(0; length) as $i | ($a[0:$i] | map(select(.sd < $a[$i].sd and .sec > 0)) | .[-10:]) as $p | ($p | map(select(.cs != null))) as $pc | select(($pc | length) >= 5) | $a[$i] + {nh:($p|length), cs10:($pc | map(.cs) | mean), os10:($p | map(.os) | mean), mn10:($p | map(.sec/60) | mean), sr10:($p | map(if .st then 1 else 0 end) | mean), c3:($pc[-3:] | map(.cs) | mean)} | . + {tilt:(.cs10 - .os10)}) | .[]' CLA-523_scripts/pg523.jsonl > CLA-523_scripts/asof523.jsonl
```

3. Persistence (report §3.2): `corr(cs10, cs)`, `corr(c3, cs)`, `corr(os10, os)`, `corr(tilt, cs − os)`, `corr(tilt, sec/60 − mn10)` overall, in close games (`|fm| ≤ 8`) and in blowouts (`|fm| ≥ 15`), on rows with `mn10 ≥ 15` and a realised `cs`. Golden values: n 3,801, 324 players, r 0.425 / 0.390 / 0.712 / 0.253 / −0.019 (close −0.036, n 1,743; blowout −0.016, n 965).

4. Tercile cut points come from strictly pre-panel rows (`sd < 2026-12-03`, `mn10 ≥ 15`, n 2,254). Tilt: −0.0333 and 0.0592. `cs10`: 0.468 and 0.632. Tilt p10 and p90: −0.135 and 0.146.

5. `legs523.jsonl`
```
cat CLA-523_scripts/pg523.jsonl CLA-346_scripts/legs346.jsonl | jq -s -c 'def mean: if length == 0 then null else add / length end; (map(select(.src == null)) | group_by(.id) | reduce .[] as $a ({}; .[$a[0].id] = ($a | sort_by(.sd)))) as $H | map(select(.src != null)) | map(. as $l | (($H[$l.id // "x"] // []) | map(select(.sd < $l.sd and .sec > 0)) | .[-10:]) as $p | ($p | map(select(.cs != null))) as $pc | (($H[$l.id // "x"] // []) | map(select(.sd == $l.sd)) | .[0]) as $tn | $l + {nh:($p|length), ncs:($pc|length), cs10:($pc | map(.cs) | mean), os10:($p | map(.os) | mean), mn10:($p | map(.sec/60) | mean), tilt:(if ($pc|length) >= 5 then (($pc | map(.cs) | mean) - ($p | map(.os) | mean)) else null end), rcs:($tn.cs // null), ros:($tn.os // null), g:($tn.g // null), mid:(if .bid != null then (.ask + .bid)/2 else .ask end)}) | .[]' > CLA-523_scripts/legs523.jsonl
```

6. Tercile cells (report §3.3): `map(select(.tilt != null and .mn10 >= 15))`, tercile `tt` from the step-4 cuts, region `mid ≥ 0.85`, grouped by `src|side|region|tt`. A cell reports n, hit, mean mid and z = (Σy − Σmid)/sqrt(Σmid(1−mid)). This z is not clustered.

7. `res_nba_fit523.jsonl`: the CLA-152 `fit` (a two-parameter offset logistic fitted by Newton steps, with a date-clustered sandwich SE) plus a walk-forward that trains on dates before D and scores D, from the ninth date on. In this jq build `exp` and `log` are zero-arity, so `def sg: 1 / (1 + ((0 - .) | exp)); def lg: (. / (1 - .)) | log;`. Features: `xt = clip(tilt/0.112, ±3)` and `xc = clip((cs10 − 0.548)/0.12, ±3)`. The full program is in the session record. It is the CLA-152 README `fit` with `mx` added to its output, followed by `[("yes","no") as $s | (true,false) as $h | ("xt","xc") as $f | ...]`.

8. Foresight mechanism cells (report §3.4): the same cells as step 6, but split by realised `|rmar|` (≤ 6 close, ≥ 15 blowout). This step is labelled foresight and is not a selector.

9. Same-team pair dependence (report §3.5): panel legs with `mid ≥ 0.80`, one leg per player, side and date (`max_by(.mid)`), and every same-team same-side pair on a date. `closer` means `cs10 ≥ 0.632`. The step reports the correlation of residuals `y − mid`, the observed count of pairs where both legs missed, and the count expected under independence.

10. `res_nba_dabble523.json`: `CLA-161_scripts/dabble_nba161.jsonl` legs with a `pf`, joined to `pg523` history by `id` with dates before the slip date. Requires `mn10 ≥ 15`.

11. `nhl_sg523.jsonl`
```
jq -c '. as $g | ($g.P | group_by(.t) | map({key:.[0].t, value:{tsh:((map(.sh)|add)/4), tpp:((map(.pp)|add)/5), toi:((map(.toi)|add)/5)}}) | from_entries) as $T | $g.P[] | . as $p | ($T[$p.t]) as $tt | {gid:$g.gid, d:$g.d, t:.t, id:.id, nm:.nm, pos:.pos, key:((.nm | split(" ")) as $w | (($w[0][0:1]) + ($w[1:] | join(""))) | ascii_upcase | explode | map(select(. >= 65 and . <= 90)) | implode), toi:.toi, pp:.pp, sh:.sh, tsh:$tt.tsh, tpp:$tt.tpp, pks:(if $tt.tsh >= 30 then ([.sh / $tt.tsh, 1] | min) else null end), pps:(if $tt.tpp >= 30 then ([.pp / $tt.tpp, 1] | min) else null end), g:.g, a:.a, pts:(.g + .a), s:.s}' CLA-152_scripts/espn_games_grading.jsonl > CLA-523_scripts/nhl_sg523.jsonl
```
Golden values: mean `pks` 0.222 (about 4/18) and mean `pps` 0.278 (about 5/18).

12. `nhl_legs523.jsonl`: `cat nhl_sg523 shadow_legs_all | jq -s`. The step drops duplicate team+key+date rows, keys history by `team|key`, keeps legs with `src != "trk_dec27"`, `slate_date < "2026-12-27"` and `result != null`, and takes the last 10 earlier games. Golden values: 2,871 legs, 2,793 with `pk10`. By source, 287 are from Dec 26 forward (`ft_dec26`), 705 are placed and 1,879 are tracked.

13. PK classes: `PKonly` (`pk10 ≥ 0.40` and `pp10 < 0.25`), `PK+PP` (`pk10 ≥ 0.40` and `pp10 ≥ 0.25`), `PPonly`, `neither`. Cells are scored against the mid (tracked and Dec 26 forward, points NO) and against the ask (placed, NO).

14. `res_nhl_pk_prod523.jsonl`: as-of `pk10`/`pp10` for every skater-game, joined to `prodj.jsonl` on `gid|nm`. Each class reports P(1+ pt), P(2+ SOG), P(3+ SOG), expected points and expected shots against what was realised. Trap: binding `(... | .[]) as $F` binds one row at a time (a generator), so wrap the generator in `[...]`.
