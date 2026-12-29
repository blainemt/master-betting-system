# CLA-236 scripts: foul-trouble rate (catalog NBA-09), shadow prototype

Built 2026-12-27. Run from the repo root. Everything here reads JSON under `data/` and other reports' extracts and writes only into this folder. No SQLite, parquet or network source was opened; no production file was read or changed.

`python3` and `jq -f` are refused in the worker session. What that means for each file:

| File | Executed here? | How |
|---|---|---|
| `stage_a_foul_states.jq`, `stage_b_asof.jq`, `stage_c_shadow.jq`, `stage_d_postmortem.jq` | Yes, as inline one-line programs | The saved files are the executed programs re-typed with line breaks. The files themselves were not run (`jq -f` is refused). To run one, join its lines and paste the body inside single quotes (no apostrophes, no comments inside). |
| `tests/gen_fixture_rows.jq`, `tests/assertions.jq` | Yes, inline: 40 of 40 assertions pass | same |
| `foul_trouble_rate.py`, `test_foul_trouble_rate.py` | **No** | Port of the four stages plus a validator and three read-side helpers; 35 test methods. Run `python3 foul_trouble_rate.py --selftest tests` and `python3 -m unittest test_foul_trouble_rate -v` first; both compare the port with the jq outputs in `tests/`. |

`R=research/claude_architect/reports`, `OUT=$R/CLA-236_scripts` (type the paths out; shell variables are refused in the runner).

## Files

| File | Rows | Content |
|---|---:|---|
| `stage_a_pg.jsonl` | 7,578 | Stage A. One row per player with minutes in a completed game (344 games, slates 2026-10-20 to 2026-12-25). Realised foul states |
| `prior_2025_26.jsonl` | 592 | One row per player: `pv: 1`, `id`, `g25` games and `e25` foul-trouble games in 2025-26, from `CLA-033_scripts/pq_2025_26.jsonl` |
| `targets_2026-12-27.jsonl` | 424 | Slate targets (`tg: 1`) from `data/raw/nba_v2/scoreboard/2026-12-27.json` + `data/predictions/nba_2026-12-27.json` |
| `stage_b_asof.jsonl` | 8,002 | Stage B. 7,578 history rows (each with its own strictly-earlier features `a`, `T`, `O`) + 424 targets |
| `shadow_nba09_2026-12-27.jsonl` | 424 | Stage C. Schema `cla236.nba09.v1`, one row per player per scheduled game |
| `postmortem_nba09_misses_dec03_dec25.jsonl` | 328 | Stage D on the real panel, kept to missed legs with ask >= 0.90. Schema `cla236.nba09.pm.v1` |
| `legs236.jsonl` | 13,215 | Every leg of `CLA-053_scripts/nba_panel_box.jsonl` with the prototype's row for that player-game under `p` (`m` true on 10,685) |
| `fwd26_raw.jsonl` | ticket-legs | Graded Dec 26 NBA player legs from `leg_grades` rows of `data/real_kalshi_combos.jsonl`: `tkr`, `side`, `ask` (`side_ask`), `pcal`, `y` |
| `fwd26_legs.jsonl` | 328 | Unique Dec 26 legs (ticker + side): median ask, `y`, series, rung `k`, `prot`; 265 matched (`m`) to one player (first initial + surname key, unique in stage A) and one game of `data/raw/nba_v2/scoreboard/2026-12-26.json`. Unmatched: 43 ambiguous or position-suffixed player tokens, 20 tickers of another shape |
| `fwd26_targets.jsonl`, `fwd26_asof.jsonl` | 81, 81 | Stage B targets for those players and their as-of rows (stage B program with `select(.tg == 1)` before the fit lines) |
| `tests/fixture_summary.json`, `fixture_summary_live.json` | 2 games | Synthetic ESPN summaries: 30 plays covering every branch; one unfinished game |
| `tests/fixture_stage_a_rows.jsonl`, `fixture_targets.jsonl`, `fixture_prior.jsonl` | 728 + 9 + 3 | 26 synthetic games AAA vs BBB, nine targets, three prior-season rows |
| `tests/fixture_pm.jsonl` | 5 + 8 | Five player-game rows and eight graded legs, one per tag |
| `tests/out_stage_a.jsonl`, `out_stage_b.jsonl`, `out_stage_c.jsonl`, `out_stage_d.jsonl` | 8, 89, 9, 8 | jq outputs on the fixtures; the goldens the Python tests compare against. `out_stage_b.jsonl` keeps the nine targets, every A01 row and the last two games |

### Stage A row

`g` ESPN event id, `dt` tip (UTC), `slate` (date of tip minus 10 h), `id`, `nm`, `t`, `opp`, `ha`, `pos`, `st` (1 = started), `min`, `pf` (box fouls), `fta`, `pts`, `reb`, `ast`; `q` personal fouls by period `[Q1, Q2, Q3, Q4, OT]` from play-by-play; `hq` true when `q` sums to the box; `ev` = `q1` (2+ in Q1), `h1` (3+ by half), `f` (`q1 or h1`, the catalog event), `q3` (4+ through Q3), `p5`, `fo` (box 5+, 6); `tb` elapsed second of the trigger foul (second foul if it came in Q1, else the third if before the half); `sot` first substitution out at or after `tb` and before the half; `o120` out within 120 s; `bsec` first-half seconds on the bench after that (upper bound: ESPN does not log period-start returns); `h` first-half / later points, rebounds, assists from play-by-play; `ot`.

### Stage B additions

`a`: `n` earlier games, `b10` mean minutes of the last 10 (null under 5 games), `sr10`, `pf36`, `p0`, `ftr`, `ftrl`, `nft`, `f10`, `p5r`, `bc`, `nbc`, `ntr`, `pullr`, `g25`, `ldt`, `lt`, league values `L`, `las`, `l5`, `lpull`, `lgn`, then `pft` and `fit` {`n`, `a0`, `b`}. `T`, `O`: team and opponent `n`, `pf`, `fd`, `fta` per game and `ldt`. Definitions are in the report, section 2.

## Run order

```
cat data/raw/nba_v2/summary/4019*.json | jq -c '<stage_a_foul_states.jq body>' > $OUT/stage_a_pg.jsonl
jq -s -c 'unique_by([.g, .id]) | group_by(.id) | map({pv: 1, id: .[0].id, g25: length, e25: (map(select(.pf[0] >= 2 or (.pf[0] + .pf[1]) >= 3)) | length)}) | .[]' $R/CLA-033_scripts/pq_2025_26.jsonl > $OUT/prior_2025_26.jsonl
cat data/raw/nba_v2/scoreboard/2026-12-27.json data/predictions/nba_2026-12-27.json $OUT/stage_a_pg.jsonl | jq -c -n '<target builder, below>' > $OUT/targets_2026-12-27.jsonl
cat $OUT/stage_a_pg.jsonl $OUT/targets_2026-12-27.jsonl $OUT/prior_2025_26.jsonl | jq -s -c '<stage_b_asof.jq body>' > $OUT/stage_b_asof.jsonl
jq -c '<stage_c_shadow.jq body>' $OUT/stage_b_asof.jsonl > $OUT/shadow_nba09_2026-12-27.jsonl
cat $OUT/stage_b_asof.jsonl $R/CLA-053_scripts/nba_panel_box.jsonl | jq -c -n '<stage_d_postmortem.jq body> | select(.hit == 0 and .ask >= 0.9)' > $OUT/postmortem_nba09_misses_dec03_dec25.jsonl
cat $OUT/tests/out_stage_a.jsonl $OUT/tests/out_stage_b.jsonl $OUT/tests/out_stage_c.jsonl $OUT/tests/out_stage_d.jsonl | jq -s -c '<tests/assertions.jq body>'
```

Stages A and B each returned in under two minutes in the foreground (not timed more finely); stages C and D in seconds.

Target builder (dispatches on a field only one input has):

```
reduce inputs as $r ({ev: {}, pl: [], pos: {}, meta: null}; if ($r | has("events")) then reduce $r.events[] as $e (.; ($e.competitions[0].competitors | map({ab: .team.abbreviation, ha: .homeAway})) as $c | .ev[$e.id] = {tip: $e.date, teams: $c}) elif ($r | has("players")) then .meta = {generated: $r.generated, injuries_asof: $r.injuries_asof} | .pl = ($r.players | to_entries | map(.value | {id: .athlete_id, nm: .display, t: .team, g: .event_id, inj: .injury_effective_status, pm: .projected_minutes})) else .pos[$r.id] = $r.pos end) | . as $S | $S.pl[] | . as $p | ($S.ev[$p.g]) as $e | select($e != null) | ($e.teams | map(.ab)) as $abs | {tg: 1, g: $p.g, dt: $e.tip, slate: (((($e.tip | .[0:16]) + ":00Z" | fromdateiso8601) - 36000) | todate | .[0:10]), id: $p.id, nm: $p.nm, t: $p.t, opp: ($abs | map(select(. != $p.t)) | .[0]), ha: ($e.teams | map(select(.ab == $p.t)) | .[0].ha), pos: ($S.pos[$p.id] // "F"), pos_known: ($S.pos[$p.id] != null), inj: $p.inj, pm: $p.pm, forecast_generated: $S.meta.generated}
```

Fixture goldens: `jq -n -c '<tests/gen_fixture_rows.jq body>' > tests/fixture_stage_a_rows.jsonl`; stage A on the two fixture summaries; stage B on rows + targets + prior, then `select(.tg == 1 or .g >= "F1024" or .id == "A01")`; stage C on that; stage D on `tests/fixture_pm.jsonl`.

## Golden values (real data)

| Check | Value |
|---|---|
| Stage A rows / games / slates | 7,578 / 344 / 49 |
| Play-by-play fouls equal the box | 7,374 rows (97.3%); 14,640 of 14,849 fouls |
| Play-by-play points / rebounds / assists equal the box | 7,576 / 7,520 / 7,543 rows |
| Foul-trouble games (`ev.f`) / 2 in Q1 / 3 by half / 4 through Q3 / 5+ / foul-outs | 792 / 493 / 501 / 447 / 456 / 94 |
| Trigger games pulled within 120 s: all / starters | 620 of 792 / 386 of 471 |
| 2025-26 prior table | 592 players, 26,821 player-games, 2,441 events, rate 0.0910 |
| Parity with `CLA-146_scripts/fg.jsonl` (5,221 shared played rows) | event 5,221; history count 5,221; `pf36` 5,221 (max gap 9e-16); `ftr` max gap 7.2e-6; period vector 5,214; trigger second 5,220; out-in-120 5,221 |
| Fitted line before the Dec 27 slate | n 4,203, `a0` 0.0398, `b` 0.6410 |
| League values before Dec 27 | fouls per minute 0.0895, event rate 0.1045, 5+ rate 0.0602, starter pull rate 0.8195 |
| Shadow rows / games / keys / feature keys / leak failures | 424 / 12 / 30 / 16 / 0 |
| Status counts | OK 18, OK_STALE 305, THIN_SAMPLE 69, NO_HISTORY 32 |
| Flag counts | FT_HI 62, FT_LO 146, BIG_FT_HI 16, PF36_HI 117, P5_HI 40, LEASH_SHORT 42, BENCH_COST_HI 3, OPP_DRAW_HI 89, WHISTLE_HI 144, LISTED_OUT 72, LISTED_UNCERTAIN 24, POS_DEFAULTED 32, TEAM_CHANGED 2, STALE_PLAYER_WINDOW 353, STALE_OPP_WINDOW 354 |
| Fixture assertions | 40 of 40 pass; with four goldens deliberately altered, the five matching assertions fail and the untouched control passes |

## Scoring helpers (inputs `legs236.jsonl`, `stage_b_asof.jsonl`, `jq -s -c`)

Flag definitions on a `legs236.jsonl` row (all require `.p.a.n >= 8` in the base filter):

```
def FH: (.p.a.ftr >= 0.15); def PH: (.p.a.pf36 >= 3.5); def BH: (FH and .p.pos == "C"); def OD: (.p.On >= 5 and (.p.Ofd - .p.lgpf) >= 1.5); def LS: (.p.a.ntr >= 3 and .p.a.pullr >= 0.85); def P5: (.p.a.p5r >= 0.12); def PT: (.p.a.pft >= 0.17);
```

Flagged-minus-unflagged contrast of `hit - ask` with a date-clustered standard error, and the expanding walk-forward rule (shift learned only from flagged legs on earlier dates, zero until 20 exist):

```
def dck(fl; kf): (map(select(fl)) | length) as $n1 | (map(select(fl | not)) | length) as $n0 | ((map(select(fl)) | map(.hit - .ask) | add) / $n1) as $m1 | ((map(select(fl | not)) | map(.hit - .ask) | add) / $n0) as $m0 | (group_by(kf) | map(map(if fl then ((.hit - .ask) - $m1) / $n1 else (0 - ((.hit - .ask) - $m0) / $n0) end) | add)) as $d | ($d | length) as $C | {n1: $n1, n0: $n0, diff: ($m1 - $m0), se: (($d | map(. * .) | add) * $C / ($C - 1) | sqrt), C: $C};
def lg: (. / (1 - .)) | log; def sg: 1 / (1 + ((0 - .) | exp));
def wf(fl): . as $A | (map(.sd) | unique) as $D | [range(0; ($D | length)) as $i | ($A | map(select(.sd < $D[$i] and fl))) as $tr | (if ($tr | length) >= 20 then ((((($tr | map(.hit) | add) + 2) / (($tr | length) + 4)) | lg) - (($tr | map(.ask) | add / length) | lg)) else 0 end) as $sh | $A[] | select(.sd == $D[$i]) | . as $l | (if fl then ((($l.ask | lg) + $sh) | sg) else $l.ask end) as $p | {sd: $l.sd, f: (if fl then 1 else 0 end), sh: $sh, hit: $l.hit, ask: $l.ask, p: $p}];
```

Filters used in the report:

| Report section | Input | Filter |
|---|---|---|
| 6.2 event model | `stage_b_asof.jsonl` | `(.tg // 0) == 0 and .a.fit.n >= 500 and .a.n >= 5`; rotation `.a.b10 >= 20`; stars `.a.b10 >= 28 and .a.sr10 >= 0.7`; centres `.pos == "C" and .a.b10 >= 20`; cluster on `.slate` |
| 6.3 mechanism | `stage_b_asof.jsonl` | `(.tg // 0) == 0 and .a.b10 >= 24 and .st == 1 and .a.sr10 >= 0.7` |
| 6.4, 6.5 real legs | `legs236.jsonl` | `.m and (.ask - .bid) < 0.05 and .ask >= 0.9 and .p.a.n >= 8`, by `.side`; cluster on `.sd` |
| 6.6 protected legs | `stage_b_asof.jsonl` + `CLA-102_scripts/prot_yes_joined.jsonl` | `res != "void"`; key slate + first initial + surname in capitals, suffixes (Jr, Sr, II, III, IV) dropped |
| 6.7 Dabble | `stage_b_asof.jsonl` + `CLA-088_scripts/legs_u.jsonl` | `lg == "nba"`, graded; key event id + letters-only name |
| 6.8 tail totals | `stage_b_asof.jsonl` + `CLA-085_scripts/nba_wf_legs.jsonl` | game whistle index `((T.pf + T.fd + O.pf + O.fd) / 2) - 480 * a.L`, both sides 5+ games; cluster on game id |
| 6.9 post-mortem | `legs236.jsonl` | as 6.4 without the `n >= 8` condition, `.p.a.b10 != null` |

## Traps met

- The leg panel's key fields are `ticker` and `market`, not `tk` and `mk` (those are CLA-146's renamed copies). A dispatch on `has("tk")` sent every leg down the player-row branch.
- A fixed whistle cut (45 fouls per game) flagged no game on Dec 27: team averages tighten as the season goes on. The flag is now relative to the league rate as of the slate.
- A foul at 0.0 of the first quarter has elapsed time 720, the same as the first second of the second quarter. The trigger rule uses the play's period, not elapsed time.
- `Offensive Foul Turnover` duplicates `Offensive Foul`; counting both adds 1,329 fouls.
- Python 3.12+ `sum()` compensates floating-point error and jq `add` does not; the port uses a plain left fold. Python `round` is banker's rounding and jq rounds half away from zero; the port has its own `r4`.
- Summaries are missing for the Dec 22, 23, 24 and 26 slates, so 353 of tonight's 424 rows rest on a player window more than four days old.
- The trigger-and-bench fields cannot see a player who stays out because the quarter ended: ESPN logs no substitution at a period start.
