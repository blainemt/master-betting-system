# CLA-242 scripts: PP1 time-on-ice share (catalog NHL-04), shadow prototype

Built 2026-12-27, 6:59–7:45 AM PT. Run from the repo root. Everything here reads JSON/JSONL under `data/` and other reports' extracts and writes only into this folder. No SQLite, parquet or network source was opened; no production file was read or changed.

`python3` and `jq -f` are refused in the worker session:

| File | Executed here? | How |
|---|---|---|
| `stage_a_espn_pp.jq`, `stage_b_asof.jq`, `stage_c_shadow.jq`, `stage_d_leg_join.jq`, `stage_e_slip_audit.jq`, `stage_f_postmortem.jq` | Yes, as inline one-line programs | The saved files are the executed programs with line breaks added. To run one, join its lines and paste the body inside single quotes (no apostrophes or comments inside) |
| `tests/` fixtures, goldens, assertions | Yes, inline: 43 of 43 pass; negative control fails as intended | below |
| `pp1_toi_share.py`, `test_pp1_toi_share.py` | **No** | Port of the six stages, validators and three read-side helpers. Run `python3 pp1_toi_share.py --selftest tests` and `python3 -m unittest test_pp1_toi_share -v` first; both compare the port with the `jq` goldens in `tests/` |

`S` below stands for `research/claude_architect/reports/CLA-242_scripts` and `R` for `research/claude_architect/reports`; type the paths out (shell variables are refused in the runner).

## Files

| File | Rows | Content |
|---|---:|---|
| `stage_a_games.jsonl` | 317 | Stage A. One row per final ESPN NHL summary (2026-10-28 to 2026-12-26 PT): `gid`, `start`, `ts`, `d` (Pacific date), `teams`, `P` skaters (`id`, `nm`, `pos`, `t`, `toi`, `pp`, `sh` seconds; `g`, `a`, `s`) |
| `targets_raw.jsonl` | 814 | Forecast universe for Dec 26 (491) and Dec 27 (323) from `data/predictions/nhl_<date>.json`: `nid`, `nm`, `t` (ESPN code), `opp`, `gen`, `fa`, `pm`, `pp` (points probability table), `sm` |
| `slate_inputs.jsonl` | 618 + 814 | Schedule rows (`sch: 1`, `d`, `h`, `a`) and the targets above with `eid`, `start`, `ha` from the ESPN slate files |
| `replay_leg_targets.jsonl` | 1,646 | Player-games behind the tracked legs of Dec 3–21 (`src: "leg"`, `nk`, start = scheduled start) |
| `replay_placed_targets.jsonl` | 625 | Player-games behind placed-ticket legs of Dec 1–22 (`src: "plc"`, `nk`, start = midnight PT of the slate date) |
| `stage_b_asof.jsonl` | 14,497 | Stage B. 11,412 history rows (`y` outcome, `f` strictly-earlier features) + 3,085 target rows (`tg: 1`, `mt` match type, `f`) |
| `shadow_all.jsonl` | 14,497 | Stage C, schema `cla242.nhl04.v1`: sources `replay_game` 11,412, `replay_leg` 1,646, `replay_placed` 625, `slate_forecast` 814 |
| `shadow_nhl04_2026-12-27.jsonl`, `shadow_nhl04_2026-12-26.jsonl` | 323, 491 | The `slate_forecast` rows of each slate |
| `leg_in.jsonl` | 2,286 | Unified leg input: `trk_dec03_21` 1,879 (graded), `ft_dec26` 299, `trk_dec27` 108 |
| `placed_nhl_parsed.jsonl`, `leg_in_placed.jsonl` | 1,660, 710 | Placed NHL player ticket-legs parsed from tickers; unique legs (`placed_dec01_22`) |
| `shadow_legs_all.jsonl` | 2,996 | Stage D, schema `cla242.nhl04.leg.v1` |
| `shadow_legs_nhl04_2026-12-27.jsonl` | 108 | Tonight's legs |
| `slip_in_kalshi.jsonl`, `slip_in_dabble.jsonl` | 8,440, 1,089 | Slip-leg inputs for stage E (224 tickets; 83 Dabble slips) |
| `shadow_slips_replay.jsonl` | 307 | Stage E, schema `cla242.nhl04.slip.v1` |
| `postmortem_nhl04_dec01_dec26.jsonl` | 2,871 | Stage F, schema `cla242.nhl04.pm.v1` (graded legs only) |
| `res_P*.json` | | Result objects quoted in the report |
| `tests/` | | `fixture_espn_summary.json`, `fixture_games.jsonl` (12 games), `fixture_slate_inputs.jsonl` (15 schedule + 11 targets), `fixture_leg_in.jsonl` (10), `fixture_slip_in.jsonl` (36 rows, 3 slips), goldens `out_stage_a.jsonl` … `out_stage_f.jsonl`, `assertions_result.json`, `assertions_negative_control.json` |

## Run order (as executed)

```
mkdir -p S/tests
cat data/raw/grading/espn_nhl_*.json | jq -c '<stage_a_espn_pp.jq>' > S/stage_a_games.jsonl
cat data/predictions/nhl_2026-12-27.json data/predictions/nhl_2026-12-26.json | jq -c '<targets_raw builder>' > S/targets_raw.jsonl
cat data/raw/nhl_v2/espn/2026-12-23.json … 2026-12-27.json R/CLA-153_scripts/sched.jsonl S/targets_raw.jsonl | jq -c -n '<slate builder>' > S/slate_inputs.jsonl
grep -h '"s":"nhl"' R/CLA-090_scripts/legs_fl.jsonl | jq -s -c '<leg-target builder>' > S/replay_leg_targets.jsonl
grep -h '"sport": "nhl"' research/loss_autopsy/legs_all.jsonl | jq -s -c '<placed parser>' > S/placed_nhl_parsed.jsonl   (then the two derived files)
cat S/stage_a_games.jsonl S/slate_inputs.jsonl S/replay_leg_targets.jsonl S/replay_placed_targets.jsonl | jq -s -c '<stage_b_asof.jq>' > S/stage_b_asof.jsonl
jq -s -c '<stage_c_shadow.jq>' S/stage_b_asof.jsonl > S/shadow_all.jsonl
jq -c 'select(.source == "slate_forecast" and .slate_date == "2026-12-27")' S/shadow_all.jsonl > S/shadow_nhl04_2026-12-27.jsonl
grep -h -E '"s":"nhl"|"l":"KXNHL|"sport":"nhl"' R/CLA-090_scripts/legs_fl.jsonl R/CLA-240_scripts/ft_dec26.jsonl R/CLA-239_scripts/trk_pts_2026-12-27.jsonl | jq -s -c '<leg_in unifier>' > S/leg_in.jsonl
cat S/shadow_all.jsonl S/leg_in.jsonl S/leg_in_placed.jsonl | jq -s -c '<stage_d_leg_join.jq>' > S/shadow_legs_all.jsonl
cat S/shadow_legs_all.jsonl S/shadow_all.jsonl S/slip_in_kalshi.jsonl S/slip_in_dabble.jsonl | jq -s -c '<stage_e_slip_audit.jq>' > S/shadow_slips_replay.jsonl
jq -c '<stage_f_postmortem.jq>' S/shadow_legs_all.jsonl > S/postmortem_nhl04_dec01_dec26.jsonl
```

Builders (one line each when run):

```
targets_raw:  def ec: {"LAK": "LA", "NJD": "NJ", "SJS": "SJ", "TBL": "TB"}[.] // .; .date as $d | .generated as $gen | (.players | to_entries | map(.value) | group_by(.event_id) | map((map(.team) | unique) as $tt | .[] | . + {tt: $tt})) | .[] | {tg: 1, d: $d, g: .event_id, nid: .athlete_id, nm: .display, t: (.team | ec), opp: ((.tt - [.team])[0] | ec), gen: $gen, fa: .markets.player_points.features_asof, pm: .markets.player_points.mean, pp: .markets.player_points.pmf, sm: .markets.player_shots_on_goal.mean}

slate builder:  def ec: (as above); reduce inputs as $r ({S: {}, E: {}, T: []}; if ($r | has("events")) then reduce $r.events[] as $e (.; ((($e.date[0:16] + ":00Z" | fromdateiso8601) - 28800) | strftime("%Y-%m-%d")) as $d | ($e.competitions[0].competitors | map({ha: .homeAway, ab: .team.abbreviation})) as $c | ($c | map(select(.ha == "home"))[0].ab) as $h | ($c | map(select(.ha == "away"))[0].ab) as $a | .S[$d + "|" + $h + "|" + $a] = {sch: 1, d: $d, h: $h, a: $a} | .E[$d + "|" + $h] = {eid: $e.id, start: $e.date, ha: "home"} | .E[$d + "|" + $a] = {eid: $e.id, start: $e.date, ha: "away"}) elif ($r | has("hg")) then .S[$r.d + "|" + ($r.h | ec) + "|" + ($r.a | ec)] = {sch: 1, d: $r.d, h: ($r.h | ec), a: ($r.a | ec)} else .T += [$r] end) | (.S[]), (.E as $E | .T[] | . + ($E[.d + "|" + .t] // {eid: null, start: null, ha: null}))

leg-target builder:  def ec: (as above); map((.tk | split("-")) as $s | (.team | ec) as $t | ($s[2] | gsub("[0-9]"; "")) as $code | ($s[1][7:]) as $mt | {tg: 1, src: "leg", d: .tip[0:10], t: $t, opp: ($mt | if startswith($t) then .[($t | length):] else .[0:(length - ($t | length))] end), start: (((.tip[0:19] + "Z" | fromdateiso8601) + 28800) | todate), eid: .gid, nk: ($code | ltrimstr($t))}) | unique_by([.d, .t, .nk]) | .[]

placed parser:  [the 32 ESPN team codes] as $TM | map(select(.market == "KXNHLPTS" or .market == "KXNHLGOAL" or .market == "KXNHLAST") | (.ticker | split("-")) as $s | ($s[1][7:]) as $mt | ([2, 3] | map(select(. as $i | ($TM | index($mt[0:$i])) != null and ($TM | index($mt[$i:])) != null)) | .[0]) as $i | select($i != null) | ($mt[0:$i]) as $aw | ($mt[$i:]) as $hm | ($s[2] | gsub("[0-9]"; "")) as $code | (if ($code | startswith($hm)) and ((($code | startswith($aw)) | not) or (($hm | length) > ($aw | length))) then $hm else $aw end) as $t | {combo, slate_date, placed, ticker, side, ask, cal_p, model_p, result, t: $t, opp: (if $t == $hm then $aw else $hm end), nk: ($code | ltrimstr($t)), rung: ($s[3] | tonumber), pu: ((.placed[0:19] + "Z" | fromdateiso8601) + 28800)}) | .[]
  targets:  map({tg: 1, src: "plc", d: .slate_date, t, opp, start: (.slate_date + "T08:00:00Z"), eid: null, nk}) | unique_by([.d, .t, .nk]) | .[]
  legs:     group_by(.ticker + ":" + .side) | map(min_by(.pu) | {src: "placed_dec01_22", leg: (.ticker + ":" + .side), ticker, side, rung, team: .t, slate_date, tip: null, logged_at: .placed, ask, bid: null, mid: null, cal_p, model_p, result: (if .result == "hit" then 1 elif .result == "miss" then 0 else null end)}) | .[]

leg_in unifier:  three branches on `has("ticker")` (tonight: latest row per leg by `logged_at`), `has("pl")` (Dec 26) and `has("s")` (Dec 3–21: `ask = la`, `mid = lm`, `bid = 2*lm - la`, `cal_p = c1`, `result = hit`), each emitting {src, leg, ticker, side, rung, team (ESPN code), slate_date, tip, logged_at, ask, bid, mid, cal_p, model_p, result}

slip_in_kalshi:  jq -c '{slip_id: .combo, kind: "kalshi_combo", slate_date, placed, sport, ticker, side, leg: (.ticker + ":" + .side), ask, result, ticket_won, ticket_n_legs, ticket_pnl}' research/loss_autopsy/legs_all.jsonl
slip_in_dabble:  jq -c '<fold>; {slip_id: .slip, kind: "dabble16", slate_date: .date, sport: .lg, event_id: .ev, player_key: ((.player // "") | fold | ascii_downcase | gsub("[^a-z]"; "")), side, stat, line, result: .hit, size, in16}' R/CLA-088_scripts/legs_u.jsonl
```

Fixture goldens: stage A on `tests/fixture_espn_summary.json`; stage B on `fixture_games.jsonl` + `fixture_slate_inputs.jsonl`; stage C on `out_stage_b.jsonl` **with the literal 500 in `p1u` replaced by 20**; stage D on `out_stage_c.jsonl` + `fixture_leg_in.jsonl`; stage E on `out_stage_d.jsonl` + `out_stage_c.jsonl` + `fixture_slip_in.jsonl`; stage F on `out_stage_d.jsonl`. `fixture_games.jsonl` came from a `jq -n` generator (12 games, start `1793000000 + n * 172800`; skater 6 of AAA promoted from game 9, skater 5 demoted from game 10, game 6 with zero PP time, game 3 against CCC with six tied skaters).

## Golden values (real data)

| Check | Value |
|---|---|
| Stage A games / skater-games / dates | 317 / 11,412 / 44 (Oct 28–Dec 11, Dec 16, Dec 17, Dec 26) |
| Look-ahead failures (`f.lts >= ts`) in stage B | 0 of 14,497 |
| Target match, forecast universe (814) | team 781, team_nk 2, other_team 4, none 27 |
| Target match, tracked legs (1,646) / placed (625) | team_nk 1,626, other_team 1, ambiguous 1, none 18 / team_nk 620, other_team 1, none 4 |
| Replay classes (11,412) | PP1 2,138, PP2 2,200, noPP 3,389, unknown 3,685 |
| Parity with CLA-152 | r(10-game share, realized) 0.8783; PP1 class right 0.8884; same-unit 2+ point pairs 6.57% vs 3.73% |
| Leg join | tracked 1,879 of 1,879; placed 710 of 710; Dec 26 294 of 299; Dec 27 108 of 108 |
| Ledger result vs ESPN box grade | 1,507 of 1,508 (tracked); 497 of 497 (placed) |
| Dec 27 player rows | 323; OK 86, OK_STALE 201, THIN_SAMPLE 22, NO_NAME_MATCH 13, NO_HISTORY 1; PP1 67, PP2 81, noPP 139, unknown 36; first-unit table trained on 7,174 rows |
| Fixture assertions | 43 of 43; negative control: 5 altered assertions fail, 3 controls pass |

## Scoring passes

Shared definitions: `st(k)` = hit, mean ask, mean mid, gap (hit − mid), standard error clustered on `k`, Brier of mid / ask / `cal_p`; `pd(k)` = paired Brier difference with a clustered error; `wf(fl)` = for each date, a log-odds shift for legs matching `fl`, learned from matching legs on earlier dates (`log((hits + 2) / (n + 4))` odds minus the odds of their mean mid; zero until 20 exist), added to the mid.

| Result file | Input | Selection |
|---|---|---|
| `res_P1_validity.json` | `shadow_all.jsonl` | `source == "replay_game"`, class known, `outcome.team_pp_sec >= 120`; blocks by `coverage` |
| `res_P2_first_unit_wf.json` | `shadow_all.jsonl` | `replay_game`, `p_first_unit_tonight != null`, team PP ≥ 120 s; event `outcome.pp_share >= 0.45`; cluster on date |
| `res_P3_real_legs.json`, `res_P3b_robustness.json` | `shadow_legs_all.jsonl` | `src` in (`trk_dec03_21`, `ft_dec26`), graded, joined, class known, `width < 0.05`, `quote_before_start`; dev clustered on date, forward on `event_id`; one-rung pass keeps the rung with ask nearest 0.90 per player-game. P3 was run before the placed legs were added, with `src != "trk_dec27"` (the same rows) |
| `res_P4_pairs_history.json` | `shadow_all.jsonl` | `replay_game`, class known; pairs of PP1 skaters by game and team |
| `res_P4b_pairs_real_legs.json` | `shadow_legs_all.jsonl` | tracked NO legs, rung 2, `width < 0.05`, pairs of different players on the same date |
| `res_P6_postmortem.json` | `postmortem_nhl04_dec01_dec26.jsonl` | NO legs, class known, `deploy_delta != null`, by `src` |
| `res_P7_placed_legs.json` | `shadow_legs_all.jsonl` | `src == "placed_dec01_22"`, graded, class known; gap against the ask |
| `res_P8_slips.json` | `shadow_slips_replay.jsonl` | by `kind`; with / without `same_unit_pairs` |
| `res_P9_team_pp_totals.json` | `shadow_all.jsonl` | one row per team-game with 5+ earlier team games; games with both teams |

## Traps met

- ESPN writes names without accents and the forecast file with them; stripping non-ASCII letters lost five of tonight's skaters until a fold table was added (`fold` in stage B).
- `$x.ticket_won // null` turns a lost ticket's `false` into null (`//` treats `false` as missing). Stage E passes the field through untouched.
- `0.7 - 0.65` is 0.04999… in floating point; the width is rounded to three places before the 5-cent test. The Python port must do the same.
- A zero-PP game makes the last-game share null (0 ÷ 0), so `pp_role_change` is null for that skater until his next game.
- A placed ticket can be struck after the puck drops; its features are taken as of midnight PT on the slate date so they cannot include its own game.
- `legs_all.jsonl` has one row per ticket leg and real tickets average 38 legs; a `.width < 0.05` filter is true for a null width in `jq` (null sorts below numbers), so the placed panel (no bid) must be selected by `src`, not by width.
- The placed-ticket file stores the NHL game id in `event_id`; the tracked files store the ESPN id. Legs are joined on date + team + player key, never on event id.
- Kalshi and ESPN both write LA, NJ, SJ, TB; the NHL feeds write LAK, NJD, SJS, TBL.
- One command of roughly 20,000 characters is refused by the shell parser; stages D, E and F must be separate calls.
- `python3 -c "print(1)"` was refused at 6:59 AM; a fork wrote the Python port without running it.

## Python port (written, never executed)

`pp1_toi_share.py` (992 lines) and `test_pp1_toi_share.py` (540 lines, 38 test methods: 7 parity tests against the `jq` goldens in `tests/` that skip and name the file if one is missing, 31 self-contained examples). Both are desk-checked only; the one `python3 -m unittest` attempt was refused by the runner.

| Name | Role |
|---|---|
| `stage_a(summary)` … `stage_f(leg_shadow_rows, exclude_src=("trk_dec27",))` | The six stages; same inputs and row shapes as the `jq` programs |
| `State`, `asof_features(st, t, o, pid, asof, d)` | Strictly-earlier feature builder behind stage B |
| `stage_c(rows, min_train=500)` | Fixtures use `min_train=20` (CLI flag `--min-train`) |
| `parse_player_ticker(ticker)` | Returns `None` for an unknown matchup |
| `validate_player_row`, `validate_leg_row` | Return a list of problems, empty when the row is valid (shadow-only fields included) |
| `load_shadow(path)`, `exposure_groups(leg_rows)` | Read-side helpers for the builders and the audit; `load_shadow` keys rows by (slate date, team, player key) |
| `compare_rows(stage, got, want)`, `selftest(dir)` | Golden comparison; `python3 pp1_toi_share.py --selftest tests` prints `selftest ok` or the first difference |

Until both commands pass, the `jq` outputs are the reference and the port is a draft.
