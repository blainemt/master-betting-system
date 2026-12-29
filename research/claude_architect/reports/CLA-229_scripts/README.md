# CLA-229 scripts: contested vs uncontested rebound share (NBA-02), shadow prototype

Run from the repo root. Everything here reads JSON under `data/` and other reports' extracts and writes only into this folder. No SQLite, parquet or network source was opened.

`python3` and `jq -f` are refused in the worker session. What that means for each file:

| File | Executed here? | How |
|---|---|---|
| `stage_a_context.jq`, `stage_b_asof.jq`, `stage_c_shadow.jq` | Yes, as inline one-line programs | The saved files are the executed programs re-flowed over several lines. The files themselves were not run with `jq -f`. To run one, join its lines and paste the body inside single quotes (they contain no apostrophes and no comments). |
| `tests/assertions.jq` | Yes, inline: 36 of 36 pass | same |
| `reb_contest_share.py`, `test_reb_contest_share.py` | **No** | Port of the three stages plus a validator, target builder and the exact-tier loader. Run `--selftest` and the unittest file first; both compare against the jq outputs in `tests/`. |

`R=research/claude_architect/reports`, `OUT=$R/CLA-229_scripts` (type the paths out; shell variables are refused in the runner).

## Files

| File | Rows | Content |
|---|---:|---|
| `stage_a_pg.jsonl` | 7,578 | Stage A. One row per player with minutes in a completed game (344 games, slates 2026-10-20 to 2026-12-25): `g` ESPN event id, `dt` tip (UTC), `slate` (date of tip minus 10 h), `id`, `nm`, `t`, `opp`, `ha`, `pos`, `st` starter, `min`, `reb`, `oreb`, `dreb`, `c` rebound-context counts |
| `targets_2026-12-27.jsonl` | 424 | Slate targets from `data/raw/nba_v2/scoreboard/2026-12-27.json` + `data/predictions/nba_2026-12-27.json`: `tg: 1`, game, team, opponent, position, injury status, projected minutes, forecast build time |
| `targets_legs.jsonl` | 1 + 1,297 | First line is a diagnostics object (`legs`, `targets`, `noid`). Then one target per (leg date, player) for every real Kalshi rebounds leg in `CLA-053_scripts/nba_panel_box.jsonl` |
| `stage_b_asof.jsonl` | 9,299 | Stage B. One as-of row per input row: 7,578 history rows (`tg: 0`, with `act` outcomes), 424 slate targets (`tgx.forecast_generated` set) and 1,297 leg targets |
| `shadow_nba02_2026-12-27.jsonl` | 424 | Stage C. Schema `cla229.nba02.v1`, one row per player per scheduled game |
| `legs229.jsonl` | 3,744 | Every real Kalshi rebounds leg with an ask (Dec 3 to Dec 25) joined to prototype features: `tk, sd, g, id, nm, pos, t, opp, side, k, ask, bid, cp, hit, gms, n, csh, cz, oz, dz, pmin, r36, last, opp_orb, opp_gms, lg_orb, in139` (true if the leg was in the CLA-139 join), `cz139` |
| `wf229.jsonl` | 15,552 | CLA-139 out-of-fold rung rows (`rg` `fl` floors / `up` ceilings, `k`, `y`, `p0`) with prototype features attached by game id + player id |
| `tests/fixture_summary.json` | 1 game | Synthetic ESPN summary, 23 plays, one play per classification branch |
| `tests/fixture_stage_a_rows.jsonl`, `tests/fixture_targets.jsonl` | 51 + 6 | Twelve synthetic games AAA vs BBB and six targets on the next slate |
| `tests/out_stage_a.jsonl`, `out_stage_b.jsonl`, `out_stage_c.jsonl` | 4, 57, 6 | jq outputs on the fixtures; these are the goldens the Python tests compare against |

Context keys in `c`: first letter `d` / `o` (defensive / offensive rebound); second letter is the miss it came from: `3` three-point miss, `j` two-point miss from 10+ feet (or a jumper with no distance), `p` two-point miss inside 10 feet or a layup / dunk / tip / hook with no distance, `b` blocked shot, `f` free throw, `u` no stored miss. `os` counts offensive rebounds of the player's own miss (also counted in its `o*` cell).

## Run order

```
cat data/raw/nba_v2/summary/*.json | jq -c '<stage_a_context.jq body>' > $OUT/stage_a_pg.jsonl
cat data/raw/nba_v2/scoreboard/2026-12-27.json data/predictions/nba_2026-12-27.json $OUT/stage_a_pg.jsonl | jq -c -n '<target builder, below>' > $OUT/targets_2026-12-27.jsonl
cat $OUT/stage_a_pg.jsonl $OUT/targets_2026-12-27.jsonl $OUT/targets_legs.jsonl | jq -s -c '<stage_b_asof.jq body>' > $OUT/stage_b_asof.jsonl
jq -s -c '<stage_c_shadow.jq body>' $OUT/stage_b_asof.jsonl > $OUT/shadow_nba02_2026-12-27.jsonl
cat $OUT/tests/out_stage_a.jsonl $OUT/tests/out_stage_b.jsonl $OUT/tests/out_stage_c.jsonl | jq -s -c '<tests/assertions.jq body>'
```

Stage A over all 344 summaries takes under a minute; stage B about ten seconds; stage C about one.

Target builder (dispatches on a field only one input has):

```
reduce inputs as $r ({ev: {}, pl: [], pos: {}, meta: null}; if ($r | has("events")) then reduce $r.events[] as $e (.; ($e.competitions[0].competitors | map({ab: .team.abbreviation, ha: .homeAway})) as $c | .ev[$e.id] = {tip: $e.date, teams: $c}) elif ($r | has("players")) then .meta = {generated: $r.generated, injuries_asof: $r.injuries_asof} | .pl = ($r.players | to_entries | map(.value | {id: .athlete_id, nm: .display, t: .team, g: .event_id, inj: .injury_effective_status, pm: .projected_minutes})) else .pos[$r.id] = {pos: $r.pos, t: $r.t} end) | . as $S | $S.pl[] | . as $p | ($S.ev[$p.g]) as $e | select($e != null) | ($e.teams | map(.ab)) as $abs | {tg: 1, g: $p.g, dt: $e.tip, slate: (((($e.tip | .[0:16]) + ":00Z" | fromdateiso8601) - 36000) | todate | .[0:10]), id: $p.id, nm: $p.nm, t: $p.t, opp: ($abs | map(select(. != $p.t)) | .[0]), ha: ($e.teams | map(select(.ab == $p.t)) | .[0].ha), pos: ($S.pos[$p.id].pos // "F"), pos_known: ($S.pos[$p.id] != null), last_t: ($S.pos[$p.id].t // null), inj: $p.inj, pm: $p.pm, forecast_generated: $S.meta.generated}
```

The `last_t` this builder writes is the last stage-A row in file order, not in time; stage B ignores it and computes the chronological last team itself.

## Golden values (real data)

| Check | Value |
|---|---|
| Stage A rows / games / slates | 7,578 / 344 / 49 |
| Twin rebounds vs box rebounds | 29,952 vs 29,951 |
| Player-games where twin defensive count equals the box / offensive | 7,544 (99.55%) / 7,553 (99.67%) |
| Position means before the Dec 27 slate (`m_csh`) | C 0.5101, F 0.4725, G 0.4243 |
| League offensive-rebound rate before Dec 27 | 0.2728 |
| `cz` vs CLA-139 `cz` on 2,919 shared legs | r = 0.99999; `CTW_HI` agrees on 2,916, `CTW_LO` on 2,915 |
| Shadow rows / games / keys per row / feature keys | 424 / 12 / 31 / 21 |
| Status counts | OK 17, OK_STALE 264, THIN_SAMPLE 111, NO_HISTORY 32 |
| Flag counts | CTW_HI 103, CTW_LO 98, GUARD_CTW_HI 48, OPP_CRASH 90, OPP_SOFT 140, LISTED_OUT 72, POS_DEFAULTED 32, STALE_PLAYER_WINDOW 353, STALE_OPP_WINDOW 354, TEAM_CHANGED 2 |
| Kalshi player prefix vs real tickers | 243 of 243 (after the hyphenated-first-name fix) |

## Scoring helpers (inputs `legs229.jsonl`, `wf229.jsonl`, `jq -s -c`)

Date-clustered mean and standard error, cell summary, flagged-minus-unflagged contrast with any cluster key:

```
def cs(f): length as $n | ((map(f) | add) / $n) as $m | (group_by(.sd) | map((map(f) | add) - length * $m)) as $d | ($d | length) as $C | {m: $m, se: ((($d | map(. * .) | add) * $C / ($C - 1) | sqrt) / $n)};
def cell: {n: length, dates: (map(.sd) | unique | length), hit: (map(.hit) | add / length), ask: (map(.ask) | add / length), d: cs(.hit - .ask), brier: (map((.hit - .ask) * (.hit - .ask)) | add / length)};
def dck(fl; kf): (map(select(fl)) | length) as $n1 | (map(select(fl | not)) | length) as $n0 | ((map(select(fl)) | map(.hit - .ask) | add) / $n1) as $m1 | ((map(select(fl | not)) | map(.hit - .ask) | add) / $n0) as $m0 | (group_by(kf) | map(map(if fl then ((.hit - .ask) - $m1) / $n1 else (0 - ((.hit - .ask) - $m0) / $n0) end) | add)) as $d | ($d | length) as $C | {n1: $n1, n0: $n0, diff: ($m1 - $m0), se: (($d | map(. * .) | add) * $C / ($C - 1) | sqrt), C: $C};
```

Expanding walk-forward rule (for each leg date, the shift comes only from flagged legs on earlier dates; zero until 20 exist):

```
def lg: (. / (1 - .)) | log; def sg: 1 / (1 + ((0 - .) | exp));
def wf(fl): . as $A | (map(.sd) | unique) as $D | [range(0; ($D | length)) as $i | ($A | map(select(.sd < $D[$i] and fl))) as $tr | (if ($tr | length) >= 20 then ((((($tr | map(.hit) | add) + 2) / (($tr | length) + 4)) | lg) - (($tr | map(.ask) | add / length) | lg)) else 0 end) as $sh | $A[] | select(.sd == $D[$i]) | . as $l | (if fl then ((($l.ask | lg) + $sh) | sg) else $l.ask end) as $p | {sd: $l.sd, f: (if fl then 1 else 0 end), sh: $sh, hit: $l.hit, ask: $l.ask, p: $p}];
```

Filters used in the report:

| Report section | Input | Filter |
|---|---|---|
| 6.2 box panel | `wf229.jsonl` | floors: `rg == "fl"`, hit `y`, prediction `p0`; ceilings: `rg == "up"`, hit `1 - y`, prediction `1 - p0`; 90%+ = prediction >= 0.9; star = `pmin >= 28 and sr >= 0.8` |
| 6.3 player flags | `legs229.jsonl` | `gms >= 8`; `CTW_HI` = `cz >= 0.156`; `CTW_LO` = `cz < -0.231`; analysed = `in139`; holdout = not `in139` |
| 6.3 opponent flag | `legs229.jsonl` | `side == "yes"`; `OPP_CRASH` = `opp_orb >= 0.2936`; narrow = `ask - bid < 0.05` |
| 6.5 protected legs | `CLA-102_scripts/prot_yes_joined.jsonl` + leg-target rows of `stage_b_asof.jsonl` | `st == "reb"`, `res != "void"`; join on leg date and ticker player segment starting with the row's Kalshi prefix |

## Traps met

- `.code | startswith(.pfx)` evaluates `.pfx` against the string, not the row; bind it first (`.pfx as $p | .code | startswith($p)`).
- A first-name hyphen must not be split when building the Kalshi prefix: Karl-Anthony Towns is `NYKKTOWNS32`, not `NYKKANTHONYTOWNS`.
- The holdout of 825 legs has only three dates once players with fewer than 8 earlier games are removed, so a date-clustered error there is meaningless; the report uses player and game clusters for it.
- One protected leg is graded `void`; counting it as a miss moves the placed-leg hit rate by 0.5 points.
- The Python `round` is banker's rounding and jq rounds half away from zero; the port uses its own `r4`.
- Summaries are missing for the Dec 22, 23, 24 and 26 slates, so every as-of window built today is 6 to 7 days old for 20 of the 24 teams on the slate.
