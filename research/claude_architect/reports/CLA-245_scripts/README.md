# CLA-245 scripts: NHL penalty and power-play value (catalog row NHL-07), shadow prototype

Run from the repo root. Everything here reads JSON and JSONL and writes only into this folder. No SQLite database, parquet file or network source was opened; no production file was edited.

`R` = `research/claude_architect/reports`, `OUT` = `R/CLA-245_scripts`, `PBP` = `research/nhl/cos050_cos051_2026-12-22/phys/pbp`. Type the paths out: shell variables are refused in the research runner.

## What ran and what did not

`python3` (every form) and `jq -f` were refused in this session (2026-12-27, from 7:09 AM PT).

| File | Executed here? | How |
|---|---|---|
| `stage_a_pp_events.jq`, `stage_a2_espn_adapter.jq`, `stage_a3_resolve_ids.jq`, `stage_b_asof_state.jq`, `stage_c_shadow.jq`, `stage_d_leg_flags.jq`, `stage_e_postmortem.jq` | Yes, as inline one-line programs | The saved files are the executed programs re-flowed over several lines (no comments, no apostrophes). To run one, join its lines and paste the body inside single quotes. Because `jq -f` is refused, the saved files themselves could not be run; they were transcribed from the executed text |
| `tests/assertions.jq` (65 assertions) | Yes, inline: 65 of 65 pass (`tests/assertions_result.json`) | `jq -c -n '<assertions.jq>' tests/expected_stage_a.jsonl tests/expected_stage_a2.jsonl tests/expected_stage_b.jsonl tests/expected_stage_b_future.jsonl tests/expected_stage_c.jsonl tests/expected_stage_d.jsonl tests/expected_stage_e.jsonl` |
| `nhl_pp_value.py`, `test_nhl_pp_value.py` | **No** | Port of all seven stages, a row validator, a ticket helper (`pp_unit_stacks`) and 27 unittest cases. Run `python3 nhl_pp_value.py --selftest` and `python3 -m unittest test_nhl_pp_value -v` first; both compare the port with the jq outputs in `tests/` |

## Run order (daily)

```
1. cat PBP/*.json                          | jq -c    '<stage_a_pp_events.jq>'     > OUT/stage_a_games.jsonl
2. cat data/raw/grading/espn_nhl_*.json    | jq -c    '<stage_a2_espn_adapter.jq>' > OUT/stage_a2_espn.jsonl
3. cat data/raw/nhl_box/<new game ids>.json | jq -c   '<box builder, below>'       > OUT/box_<date>.jsonl
4. cat OUT/stage_a2_espn.jsonl OUT/box_<date>.jsonl | jq -s -c '<stage_a3_resolve_ids.jq>' > OUT/stage_a_<date>.jsonl
5. cat data/raw/nhl_v2/schedule/<slate>.json data/predictions/nhl_<slate>.json | jq -c -n '<slate target builder, below>' > OUT/targets_slate_<slate>.jsonl
6. cat OUT/stage_a_games.jsonl OUT/stage_a_<date>.jsonl OUT/targets_slate_<slate>.jsonl | jq -s -c '<stage_b_asof_state.jq>' > OUT/stage_b_asof.jsonl
7. jq -c 'select(.kind == "sg" or .kind == "sp" or .kind == "final")' OUT/stage_b_asof.jsonl | jq -s -c '<stage_c_shadow.jq>' > OUT/shadow_nhl07_<slate>.jsonl
8. grep -h -E "KXNHLPTS-<token>" research/forward_tracker/log.jsonl | jq -c '<tracker slimmer, below>' | jq -s -c '<last pre-game quote, below>' > OUT/trk_pts_last.jsonl
9. cat OUT/shadow_nhl07_<slate>.jsonl OUT/trk_pts_last.jsonl | jq -s -c '<stage_d_leg_flags.jq>' > OUT/shadow_legs_nhl07_<slate>.jsonl
10. after settlement: jq -c '<stage_e_postmortem.jq>' <legs with w, ypts, yppp> > OUT/postmortem_<date>.jsonl
```

Step 1 covers the games with NHL play-by-play on disk (600, through Dec 22). Steps 2–4 are the fallback for games that have only an ESPN summary and an NHL box score (Dec 26: games 2026020601–611). Stage A over 600 files: under a minute. Stage A2 over 317 files: under a minute. Stage B over 611 games: about a minute. C and D: seconds.

Box builder (step 3):

```
. as $G | select($G.gameDate == "2026-12-26") | {bx: 1, gid: $G.id, d: $G.gameDate, start: $G.startTimeUTC, h: $G.homeTeam.abbrev, a: $G.awayTeam.abbrev, hg: $G.homeTeam.score, ag: $G.awayTeam.score, P: [(["awayTeam", "homeTeam"][] as $side | (($G.playerByGameStats[$side].forwards // []) + ($G.playerByGameStats[$side].defense // []))[] | {p: .playerId, sn: .name.default, t: (if $side == "homeTeam" then "h" else "a" end), pos: (if .position == "D" then "D" else "F" end), g: .goals, a: .assists, pts: .points, ppg: .powerPlayGoals, pim: .pim, s: .sog})]}
```

Slate target builder (step 5; dispatches on a field only the schedule has):

```
reduce inputs as $r ({ev: {}, pl: [], gen: null}; if ($r | has("gameWeek")) then reduce ($r.gameWeek[] | .date as $dd | .games[] | . + {dd: $dd}) as $e (.; .ev[($e.id | tostring)] = {d: $e.dd, start: $e.startTimeUTC, a: $e.awayTeam.abbrev, h: $e.homeTeam.abbrev}) else (.gen = $r.generated | .pl = ($r.players | [.[]] | map({id: .athlete_id, nm: .display, t: .team, g: .event_id, pm: .markets.player_points.mean, pp: .markets.player_points.pmf, fa: .markets.player_points.features_asof}))) end) | . as $S | $S.pl[] | . as $p | $S.ev[$p.g] as $e | select($e != null and $e.d == "2026-12-27") | {tg: 1, d: $e.d, g: $p.g, id: $p.id, nm: $p.nm, t: $p.t, opp: (if $p.t == $e.h then $e.a else $e.h end), ha: (if $p.t == $e.h then "home" else "away" end), start: $e.start, pgen: $S.gen, pm: $p.pm, pp: $p.pp, fa: $p.fa}
```

Tracker slimmer and last pre-game quote (step 8):

```
{l: .leg, k: .ticker, ev: .event, pl: .player, tm: .team, eg: .game_id, teams, tip, sd: .side, th: .threshold, ask, bid, mp: .model_p, cp: .cal_p, t: .logged_at, gen: .model_generated}
group_by(.l) | map((map(select(.t < .tip)) | max_by(.t)) as $pre | (max_by(.t)) as $last | if $pre == null then ($last + {pretip: false, nq: length}) else ($pre + {pretip: true, nq: length}) end) | .[]
```

Dec 26 graded legs (`fwd26_legs.jsonl`): stage B `kind: "p"` rows of 2026-12-26 keyed by team + folded name, joined to the `26DEC26` rows of `trk_pts_last.jsonl`; a NO leg wins when official points are below the rung. The join program is the first half of the command that wrote `res_H1_dec26_legs.json` (report section 7.1).

## Row shapes between stages

- Stage A / A3 game row: `{id, d, h, a, hg, ag, src?, T: {pp_h, pp_a, pen_h, pen_a, pna_h, pna_a, ppg_h, ppg_a, shg_h, shg_a}, P: [{p, t, pos, n, g, a, s, ppg, ppas, pt, pd, pim, …}]}`. `pen_*` carry the power-play-creating weight, `pna_*` are raw penalty counts, `pp_*` are seconds. `src` is absent for play-by-play rows and `espn+box` for fallback rows.
- Stage A2 row: the same with ESPN ids (`eid`, `P[].en`), `utc`, and the official `ppo_*`, `tppg_*` team stats. ESPN power-play seconds are skater power-play ice time / 5; stage A3 multiplies by 1.0776.
- Stage B rows: `kind` `g` (history game: `f` as-of features, `R` realised), `p` (history skater-game: `f`, `y`), `sg` / `sp` (slate game / skater), `final` (end state: `PL`, `TM`, `LG`, `LP`, `LD`).
- Stage C rows: schema `cla245.nhl07.v1`, `kind` `game` or `player` (report section 9).
- Stage D rows: schema `cla245.nhl07.leg.v1`, `kind` `leg`.
- Stage E: the input leg row plus `post_mortem_tag`.

## Files

| File | Rows | Content |
|---|---:|---|
| `stage_a_games.jsonl` | 600 | Stage A rows, Sep 29 – Dec 22 2026. Byte-identical to `R/CLA-155_scripts/tg155.jsonl` |
| `stage_a2_espn.jsonl` | 317 | Stage A2 rows for every final ESPN summary on disk (Oct 28 – Dec 26) |
| `box_2026-12-26.jsonl` | 11 | Official box rows for the Dec 26 games |
| `stage_a_dec26.jsonl` | 11 | Stage A3 rows (395 of 396 skaters resolved), with a `chk` block |
| `targets_slate_2026-12-27.jsonl` | 323 | Slate targets with the production points pmf |
| `stage_b_asof.jsonl` | 22,937 | 611 `g`, 21,995 `p`, 7 `sg`, 323 `sp`, 1 `final` |
| `shadow_nhl07_2026-12-27.jsonl` | 330 | Stage C: 7 game rows, 323 player rows |
| `trk_pts_last.jsonl` | 407 | Last pre-game tracker row per `KXNHLPTS` leg, Dec 26 (299) and Dec 27 (108) |
| `shadow_legs_nhl07_2026-12-27.jsonl` | 108 | Stage D leg rows for tonight |
| `fwd26_legs.jsonl` | 299 | Dec 26 legs with features and the box-score result (292 joined) |
| `postmortem_2026-12-26.jsonl` | 292 | Stage E on the Dec 26 legs |
| `res_V1_parity_cla155.json` | | Stage B against `CLA-155_scripts/pf155.jsonl` (report 5.1) |
| `res_V2_espn_vs_pbp.json` | | ESPN adapter against play-by-play on 306 shared games (report 5.2) |
| `res_C1_pp_point_calibration.json`, `res_C1b_drift_scaling.json` | | Skater power-play point probability by fold, reliability bins, drift scaling, label cut points (report 6.1–6.3) |
| `res_C2_game_pp_goal_calibration.json` | | Game power-play goal probabilities and the penalty level by month (report 6.4) |
| `res_H1_dec26_legs.json`, `res_H2_dec26_contrasts.json` | | Dec 26 unseen-slate leg tables and game-clustered contrasts (report 7.1–7.2). The tight-quote row in the report uses widths rounded to the cent (275 legs); the file's `no_tight_lt5c` cell (276) used raw float widths |
| `res_A1_pp_risk_on_real_legs.json` | | Power-play-driven losses by the feed probability, Dec 3–21 legs (report 7.3) |
| `res_A2_pp_unit_pairs.json`, `res_A2b_pair_jackknife.json` | | Same-team NO 2+ pairs by power-play exposure (report 7.4) |
| `tests/fixture_pbp_game.json` | 1 game | 21 plays: power-play, short-handed, empty-net, extra-attacker and shootout goals; minor, double minor, coincidental, fighting, misconduct and major penalties |
| `tests/fixture_espn_summary.json` | 1 game | The same story in ESPN layout, plus a bench minor and a scratched skater |
| `tests/fixture_stage_b_inputs.jsonl`, `tests/fixture_future_games.jsonl` | 6, 2 | Three games on three dates (one from the fallback source), three slate targets (one unknown player); two games on or after the slate date as a leak canary |
| `tests/fixture_stage_c_rows.jsonl`, `tests/fixture_legs.jsonl`, `tests/fixture_settled_legs.jsonl` | 6, 6, 6 | Threshold boundaries (exactly 10 games, 0.35, 2.92, 0.20), an accented name, a 5-cent quote, a quote after the start, another slate, an unjoined leg |
| `tests/expected_stage_*.jsonl` | | jq outputs on the fixtures; the goldens the Python tests compare against |

Fixture note: in `fixture_stage_c_rows.jsonl` player 503 has `p_ppp1` set to exactly 0.20 by hand to test the boundary, so its `p_pp_point_drift_adj` (computed from `pppr`) is not consistent with it. That is intended.

## Scoring helpers (inline `jq -s -c`)

```
def fold: if .d < "2026-11-01" then "pre" elif .d <= "2026-11-13" then "F1" elif .d <= "2026-11-25" then "F2" elif .d <= "2026-12-09" then "F3" elif .d <= "2026-12-22" then "F4" else "H" end;
def cs(f): length as $n | ((map(f) | add) / $n) as $m | (group_by(.d) | map((map(f) | add) - length * $m)) as $D | ($D | length) as $C | {n: $n, m: $m, se: (if $C > 1 then ((($D | map(. * .) | add) * $C / ($C - 1) | sqrt) / $n) else null end)};
```

`cs` is the date-clustered standard error of a mean (group by `.eg` instead of `.d` for the one-slate tables, which cluster by game). Contrasts use per-cluster sums of `(v − m1)/n1` for group one and `−(v − m0)/n0` for group two. Eligibility everywhere: player, own team and opponent each with 10 earlier games. Pair correlation: `sum((w_i − ask_i)(w_j − ask_j)) / sum(sqrt(ask_i(1 − ask_i) ask_j(1 − ask_j)))` over same-team, same-game NO 2+ pairs of different players; the jackknife leaves one slate date out at a time.

## Traps met

- jq `.[]` on an object returns values in insertion order here, not key order; the Python port relies on dict insertion order and the tests compare player lists as written.
- `0.85 − 0.80` is `0.04999…` in floating point, so a 5-cent quote failed a raw `>= 0.05` test while `0.93 − 0.88` passed it. Stage D compares the width rounded to four places.
- The tracker token was first built with a literal `26` year; stage D now takes it from the slate date, so January 2027 slates match.
- ESPN's goal `strength` is the official label and counts 391 power-play goals on 306 games where the situation-code rule (both goalies in net, more skaters) counts 383. The state mixes the two definitions only for fallback games.
- ESPN lists the two Elias Petterssons on Vancouver under the same short name and different position groups than the NHL box; the defenceman stays unresolved and is dropped from the Dec 26 state.
- Accents: without the code-point fold table 2% of skaters fail a letters-only name join (Slafkovský, Fehérváry, Björck, Lekkerimäki, Brandsegg-Nygård).
- The cumulative league penalty mean runs high late in the season (2.88 against 2.67 over the trailing 30 days on Dec 27), and so do fixed cut points: under the CLA-155 cuts 41% of December skater-games are labelled `low`. Use `opp_pen_rank` for anything forward.
- `date` showed 12 minutes used when it felt like 35.
