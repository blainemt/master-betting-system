# CLA-603 scripts: contested vs uncontested rebound share × live steam / injury news

Worker 3, 2026-12-28 (04:42 to about 05:05 PT). Everything below ran as inline `jq` from `/workspace/master-betting/research/claude_architect/reports`. `python3 script.py` is refused in this runner, so `reb_share_live_gate.py` was **never executed**; run `python3 reb_share_live_gate.py --selftest` first.

No SQLite file was opened. No outcome dated Dec 27, 2026 or later was opened: the inputs end at Dec 25 box scores and Dec 26 tracker rows, and Dec 27 slate rows in `stage_b_asof.jsonl` have `act = null`.

## Inputs reused (not rebuilt)

| File | Rows | What |
|---|---|---|
| `CLA-229_scripts/stage_b_asof.jsonl` | 9,299 | As-of player rows: `cz` (contested-like share z), `oz` (offensive share z), `r36`, `pmin`, `pos`, `act` (realised box) |
| `CLA-229_scripts/legs229.jsonl` | 3,744 | Real Kalshi NBA rebounds legs, Dec 3–25: ask, bid, side, k, hit, share features |
| `CLA-113_scripts/games_nba.jsonl` | 344 | DraftKings open/close total (`to`,`tc`) and home spread (`so`,`sc`) |
| `CLA-114_scripts/rx.jsonl` | 14,421 (4,080 REB) | Tracker quotes around ESPN injury events: last mid before the stamp (`m0`), last pregame mid (`mL`) |
| `CLA-033_scripts/pq_2026_27.jsonl` | per player-game | Rebounds by quarter (`reb[0..4]`) |

## Files written here

- `rx_reb.jsonl`: the REB rows of `rx.jsonl` (`grep REB`).
- `inj603.jsonl` (3,959): rx REB rows joined to box outcome and share features by game id + player name.
- `vac603.jsonl` (658 team-games): rebounding vacancy per team-game. A player counts as absent if he played 20+ min in the team's previous game and has no box row today. `vac` = sum of the absent players' as-of `r36*pmin/36`. `big_out` counts absent players with pos C or 7+ expected rebounds.
- `reb_share_live_gate.py`: prototype (stdlib only, never executed).

## Programs (as run)

P1, injury join (writes `inj603.jsonl`):
```
cat CLA-229_scripts/stage_b_asof.jsonl CLA-603_scripts/rx_reb.jsonl | jq -n -c 'reduce inputs as $r ({b:{},p:{},x:[]}; if $r|has("eid") then .x += [$r] else (if $r.act != null then .b[$r.g+"_"+$r.nm] = $r else . end) | .p[$r.id] = {pos:$r.pos, r36:($r.r36 // .p[$r.id].r36)} end) | . as $s | $s.x[] | . as $q | ($q.eid|split("|")) as $e | ($s.b[$e[1]+"_"+$q.pl]) as $b | select($b != null) | {g:$e[1], eid:$q.eid, cls:$q.cls, rel:$q.rel, eb10:$q.eb10, eid_p:$e[0], epos:$s.p[$e[0]].pos, er36:$s.p[$e[0]].r36, pl:$q.pl, pos:$b.pos, thr:$q.thr, sd:$q.sd, m0:$q.m0, mL:$q.mL, a0:$q.a0, aL:$q.aL, t0:$q.t0, tL:$q.tL, d:$q.d, tip:$q.tip, reb:$b.act.reb, min:$b.act.min, pmin:$b.pmin, r36:$b.r36, cz:$b.cz, oz:$b.oz, csh:$b.csh, hit:(if $q.sd=="yes" then (if $b.act.reb >= $q.thr then 1 else 0 end) else (if $b.act.reb < $q.thr then 1 else 0 end) end)}' > CLA-603_scripts/inj603.jsonl
```

P2, injury cells (report §3.1): filter `cls=="OUT" and eb10 >= 20`, orient to YES (`no` → 1−mid, 1−hit), residual = y − pL, SE clustered by event `eid`. Big = event player pos C or as-of r36 ≥ 9.

P3, vacancy table (writes `vac603.jsonl`):
```
jq -s -c 'map(select(.act != null and .act.min != null)) | group_by(.t) | map(group_by(.g) | map({g:.[0].g, t:.[0].t, s:.[0].slate, pl:map({id, nm, pos, min:.act.min, er:(if .r36 != null and .pmin != null then .r36 * .pmin / 36 else null end)})}) | sort_by(.s) | . as $L | [range(1; length) as $i | ($L[$i-1].pl | map(select(.min >= 20))) as $prev | ($L[$i].pl | map(.id)) as $now | ($prev | map(select(.id as $x | $now | index($x) | not))) as $out | {g:$L[$i].g, t:$L[$i].t, s:$L[$i].s, n_out:($out|length), vac:($out|map(.er // 0)|add // 0), big_out:($out|map(select(.pos=="C" or ((.er//0) >= 7)))|length), outs:($out|map(.nm))}]) | flatten | .[]' CLA-229_scripts/stage_b_asof.jsonl > CLA-603_scripts/vac603.jsonl
```
Golden: 658 team-games, 208 with any absence, 60 with a big out, 127 with `vac >= 4`.

P4, box mechanism (report §3.2): `cat vac603 stage_b_asof | jq -n` reduce. Rows need `gms >= 5`, `act.min >= 10`, r36 present. `rate_res` = reb − r36·min/36 (realised minutes). `tot_res` = reb − r36·pmin/36 (pregame minutes). `dmin` = min − pmin. Game-clustered SE.

P5, real legs × vacancy (report §3.3): `cat vac603 legs229 | jq -n` reduce. mid = (ask+bid)/2 when bid > 0, else ask. res = hit − mid on the leg's own side. Game-clustered SE.

P6, walk-forward (report §3.4): train = NO legs with `vac >= 4` and `sd < 2026-12-14`. shift = mean residual × n/(n+100) = +3.2 pp (n 123). Test = `sd >= 2026-12-14`: NO mid + shift, YES mid − shift, capped at [0.005, 0.995]. Brier gain clustered by game.
Golden: NO test n 170, 18 games, +33.4e-4, t 2.17. YES test n 130, −1.9e-4, t −0.08.

P7, steam (report §3.5): `cat games_nba legs229 | jq -n`. Total move bucket `tc − to` ≤ −2 / ≥ +2. `blow` = |sc| ≥ 10. `sw` = |sc| − |so| ≥ 2. 88 games join.

P8, halftime persistence (report §3.6): `cat stage_b_asof pq_2026_27 | jq -n`. Rows need `act.min >= 20` and `gms >= 5`. e = r36·pmin/72. d1 = H1 reb − e. r2 = H2 reb (Q3+Q4) − e. Hot = d1 ≥ 2. Date halves split at 2026-11-25.

The full one-line programs for P2 and P4–P8 are in the session transcript. Each follows the same `def st:` cell-statistics helper shown in the report appendix.
